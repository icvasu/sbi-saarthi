import asyncio
import json
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from core.redis import get_redis
from models.models import LifeEvent, Customer, Transaction
from agents.signal_agent import classify_life_event

router = APIRouter()


@router.get("/stream")
async def stream_events():
    """Server-Sent Events stream for the real-time dashboard."""
    async def event_generator():
        redis = get_redis()
        pubsub = redis.pubsub()
        await pubsub.subscribe("life_events_channel")
        try:
            async for message in pubsub.listen():
                if message["type"] == "message":
                    yield f"data: {message['data']}\n\n"
                await asyncio.sleep(0.1)
        finally:
            await pubsub.unsubscribe("life_events_channel")

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.get("/")
async def list_events(db: AsyncSession = Depends(get_db)):
    """Return recent life events for the dashboard."""
    result = await db.execute(
        select(LifeEvent).order_by(desc(LifeEvent.detected_at)).limit(50)
    )
    events = result.scalars().all()
    return [
        {
            "id": e.id,
            "customer_id": e.customer_id,
            "event_type": e.event_type,
            "confidence_score": e.confidence_score,
            "status": e.status,
            "detected_at": e.detected_at.isoformat(),
            "signal_data": e.signal_data,
        }
        for e in events
    ]


@router.post("/simulate")
async def simulate_event(
    customer_id: str,
    event_type: str = "salary_jump",
    db: AsyncSession = Depends(get_db),
):
    """Trigger a demo life event for testing — pushes to Redis Streams."""
    redis = get_redis()
    txn_data = {
        "customer_id": customer_id,
        "event_type": event_type,
        "amount": "118000",
        "transaction_type": "credit",
        "description": "SALARY CREDIT",
    }
    msg_id = await redis.xadd("transactions", txn_data)

    # Also publish to SSE channel for dashboard
    await redis.publish("life_events_channel", json.dumps({
        "type": "transaction_added",
        "customer_id": customer_id,
        "event_type": event_type,
        "message_id": msg_id,
    }))

    return {"status": "event_queued", "message_id": msg_id}
