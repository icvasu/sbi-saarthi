"""
Signal Detection Agent
Consumes the Redis Streams transaction feed and classifies life events.
"""
import asyncio
import json
import time
from datetime import datetime, timedelta
from typing import Optional
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import settings
from core.database import AsyncSessionLocal
from core.redis import get_redis
from models.models import Transaction, Customer, LifeEvent


STREAM_KEY = "transactions"
CONSUMER_GROUP = "signal-agents"
CONSUMER_NAME = "signal-agent-1"


def detect_salary_jump(recent_credits: list[float]) -> tuple[bool, float]:
    """Salary jump: latest month 3x+ vs 3-month average, at least 3 data points."""
    if len(recent_credits) < 3:
        return False, 0.0
    baseline = sum(recent_credits[1:]) / len(recent_credits[1:])
    if baseline == 0:
        return False, 0.0
    ratio = recent_credits[0] / baseline
    if ratio >= 3.0:
        confidence = min(0.95, 0.70 + (ratio - 3.0) * 0.05)
        return True, round(confidence, 2)
    return False, 0.0


def detect_final_emi(debits: list[dict]) -> tuple[bool, float]:
    """Final EMI: regular fixed debit suddenly stops."""
    if len(debits) < 4:
        return False, 0.0
    amounts = [d["amount"] for d in debits]
    # Check regularity: std_dev low in older months, missing in latest
    if len(set(amounts[1:])) <= 2 and amounts[0] == 0:
        return True, 0.88
    return False, 0.0


def detect_large_outflow(recent_debits: list[float], avg_monthly: float) -> tuple[bool, float]:
    """Marriage/property: large one-time outflow significantly above average spending."""
    if not recent_debits or avg_monthly == 0:
        return False, 0.0
    max_debit = max(recent_debits)
    ratio = max_debit / avg_monthly
    if ratio >= 5.0:
        confidence = min(0.92, 0.70 + (ratio - 5.0) * 0.02)
        return True, round(confidence, 2)
    return False, 0.0


async def classify_life_event(
    customer_id: str,
    db: AsyncSession
) -> Optional[dict]:
    """Run all classifiers against the customer's last 90 days of transactions."""
    cutoff = datetime.utcnow() - timedelta(days=90)
    result = await db.execute(
        select(Transaction)
        .where(and_(
            Transaction.customer_id == customer_id,
            Transaction.created_at >= cutoff
        ))
        .order_by(Transaction.created_at.desc())
    )
    transactions = result.scalars().all()

    if not transactions:
        return None

    # Group credits by month
    monthly_credits: dict[str, float] = {}
    for txn in transactions:
        if txn.transaction_type == "credit":
            month_key = txn.created_at.strftime("%Y-%m")
            monthly_credits[month_key] = monthly_credits.get(month_key, 0) + float(txn.amount)

    sorted_months = sorted(monthly_credits.keys(), reverse=True)
    credit_series = [monthly_credits[m] for m in sorted_months]

    # Classifier 1: Salary jump
    fired, conf = detect_salary_jump(credit_series)
    if fired and conf >= settings.signal_confidence_threshold:
        return {
            "event_type": "salary_jump",
            "confidence_score": conf,
            "signal_data": {
                "latest_credit": credit_series[0] if credit_series else 0,
                "baseline_avg": sum(credit_series[1:3]) / 2 if len(credit_series) > 1 else 0,
                "months_analyzed": len(credit_series),
            }
        }

    # Classifier 2: Large outflow (marriage/property)
    debits = [float(t.amount) for t in transactions if t.transaction_type == "debit"]
    avg_monthly_spend = sum(debits) / max(len(debits), 1) * 30
    fired, conf = detect_large_outflow(debits[:5], avg_monthly_spend)
    if fired and conf >= settings.signal_confidence_threshold:
        return {
            "event_type": "large_outflow",
            "confidence_score": conf,
            "signal_data": {"max_debit": max(debits[:5]) if debits else 0}
        }

    return None


async def process_transaction_event(event_data: dict, db: AsyncSession):
    """Handle a single transaction event from the stream."""
    customer_id = event_data.get("customer_id")
    if not customer_id:
        return

    # Check customer exists and hasn't opted out
    result = await db.execute(select(Customer).where(Customer.id == customer_id))
    customer = result.scalar_one_or_none()
    if not customer or customer.opted_out:
        return

    # Check suppression window
    if customer.last_contacted_at:
        days_since = (datetime.utcnow() - customer.last_contacted_at).days
        if days_since < settings.suppression_days:
            return

    # Check for existing active life events
    result = await db.execute(
        select(LifeEvent).where(and_(
            LifeEvent.customer_id == customer_id,
            LifeEvent.status.in_(["detected", "qualified", "engaged"])
        ))
    )
    if result.scalar_one_or_none():
        return  # Already being processed

    # Run classifiers
    event = await classify_life_event(customer_id, db)
    if not event:
        return

    # Create life event record
    life_event = LifeEvent(
        customer_id=customer_id,
        event_type=event["event_type"],
        confidence_score=event["confidence_score"],
        signal_data=event["signal_data"],
        status="detected",
    )
    db.add(life_event)
    await db.commit()
    await db.refresh(life_event)

    # Push to qualification queue
    redis = get_redis()
    await redis.xadd(
        "qualification_queue",
        {"life_event_id": life_event.id, "customer_id": customer_id}
    )
    print(f"[SignalAgent] Event detected: {event['event_type']} "
          f"for customer {customer_id} (confidence: {event['confidence_score']})")


async def run_signal_agent():
    """Main loop: consume Redis Streams and process transaction events."""
    redis = get_redis()

    # Create consumer group (ignore if exists)
    try:
        await redis.xgroup_create(STREAM_KEY, CONSUMER_GROUP, id="0", mkstream=True)
    except Exception:
        pass

    print("[SignalAgent] Started — listening for transactions...")
    while True:
        try:
            messages = await redis.xreadgroup(
                CONSUMER_GROUP, CONSUMER_NAME,
                {STREAM_KEY: ">"}, count=10, block=1000
            )
            if not messages:
                continue

            async with AsyncSessionLocal() as db:
                for _, events in messages:
                    for event_id, data in events:
                        t0 = time.time()
                        try:
                            await process_transaction_event(data, db)
                            await redis.xack(STREAM_KEY, CONSUMER_GROUP, event_id)
                        except Exception as e:
                            print(f"[SignalAgent] Error processing {event_id}: {e}")
                        finally:
                            elapsed = int((time.time() - t0) * 1000)
                            print(f"[SignalAgent] Processed {event_id} in {elapsed}ms")

        except asyncio.CancelledError:
            break
        except Exception as e:
            print(f"[SignalAgent] Stream error: {e}")
            await asyncio.sleep(2)
