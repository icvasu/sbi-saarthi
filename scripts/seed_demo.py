"""
Seed synthetic demo data — 10 customers + realistic transactions.
Run once after docker-compose up.
"""
import asyncio
import random
from datetime import datetime, timedelta
from decimal import Decimal
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))

from core.database import AsyncSessionLocal, init_db
from models.models import Customer, Transaction, Base
from sqlalchemy.ext.asyncio import create_async_engine


CUSTOMERS = [
    {"name": "Priya Sharma", "preferred_language": "hindi", "scenario": "salary_jump"},
    {"name": "Rajesh Kumar", "preferred_language": "hindi", "scenario": "final_emi"},
    {"name": "Meera Nair", "preferred_language": "english", "scenario": "large_outflow"},
    {"name": "Arjun Reddy", "preferred_language": "telugu", "scenario": "salary_jump"},
    {"name": "Kavitha Sundaram", "preferred_language": "tamil", "scenario": "final_emi"},
    {"name": "Suresh Patel", "preferred_language": "english", "scenario": "salary_jump"},
    {"name": "Ananya Das", "preferred_language": "bengali", "scenario": "large_outflow"},
    {"name": "Vikram Joshi", "preferred_language": "marathi", "scenario": "salary_jump"},
    {"name": "Deepa Iyer", "preferred_language": "english", "scenario": "final_emi"},
    {"name": "Mohammed Ali", "preferred_language": "hindi", "scenario": "salary_jump"},
]


def generate_transactions(customer_id: str, scenario: str) -> list[dict]:
    txns = []
    now = datetime.utcnow()

    if scenario == "salary_jump":
        # 3 months of ₹40K salary, then this month ₹1.2L
        for i in range(3, 0, -1):
            txns.append({
                "customer_id": customer_id,
                "amount": Decimal("40000"),
                "transaction_type": "credit",
                "description": "SALARY CREDIT - EMPLOYER",
                "channel": "net_banking",
                "created_at": now - timedelta(days=i * 30),
            })
        txns.append({
            "customer_id": customer_id,
            "amount": Decimal("118000"),
            "transaction_type": "credit",
            "description": "SALARY CREDIT - NEW EMPLOYER",
            "channel": "net_banking",
            "created_at": now - timedelta(days=1),
        })
        # Regular debits
        for i in range(6):
            txns.append({
                "customer_id": customer_id,
                "amount": Decimal(str(random.randint(5000, 20000))),
                "transaction_type": "debit",
                "description": "UPI PAYMENT",
                "channel": "upi",
                "created_at": now - timedelta(days=random.randint(1, 90)),
            })

    elif scenario == "final_emi":
        # 12 months of ₹22K EMI, then last month nothing
        for i in range(12, 1, -1):
            txns.append({
                "customer_id": customer_id,
                "amount": Decimal("22000"),
                "transaction_type": "debit",
                "description": "EMI - SBI HOME LOAN",
                "channel": "net_banking",
                "created_at": now - timedelta(days=i * 30),
            })
        # Also credit ₹22K back for "final EMI refund" scenario
        txns.append({
            "customer_id": customer_id,
            "amount": Decimal("22000"),
            "transaction_type": "credit",
            "description": "FINAL EMI SETTLEMENT",
            "channel": "net_banking",
            "created_at": now - timedelta(days=5),
        })
        txns.append({
            "customer_id": customer_id,
            "amount": Decimal("65000"),
            "transaction_type": "credit",
            "description": "SALARY CREDIT",
            "channel": "net_banking",
            "created_at": now - timedelta(days=2),
        })

    elif scenario == "large_outflow":
        # Regular spending then a huge one-time outflow
        txns.append({
            "customer_id": customer_id,
            "amount": Decimal("65000"),
            "transaction_type": "credit",
            "description": "SALARY CREDIT",
            "channel": "net_banking",
            "created_at": now - timedelta(days=3),
        })
        txns.append({
            "customer_id": customer_id,
            "amount": Decimal("350000"),
            "transaction_type": "debit",
            "description": "NEFT TRANSFER - WEDDING VENUE",
            "channel": "net_banking",
            "created_at": now - timedelta(days=1),
        })
        for i in range(5):
            txns.append({
                "customer_id": customer_id,
                "amount": Decimal(str(random.randint(3000, 15000))),
                "transaction_type": "debit",
                "description": "UPI PAYMENT",
                "channel": "upi",
                "created_at": now - timedelta(days=random.randint(10, 60)),
            })

    return txns


async def seed():
    await init_db()

    async with AsyncSessionLocal() as db:
        acc_num = 10000000000
        for i, c_data in enumerate(CUSTOMERS):
            customer = Customer(
                account_number=str(acc_num + i),
                name=c_data["name"],
                preferred_language=c_data["preferred_language"],
                digital_score=random.randint(30, 85),
                risk_profile=random.choice(["low", "medium", "high"]),
            )
            db.add(customer)
            await db.flush()

            for txn_data in generate_transactions(customer.id, c_data["scenario"]):
                txn = Transaction(**txn_data)
                db.add(txn)

        await db.commit()
        print(f"[seed] Created {len(CUSTOMERS)} customers with transactions.")
        print("[seed] Run 'python scripts/embed_kb.py' next to set up the RAG knowledge base.")


if __name__ == "__main__":
    asyncio.run(seed())
