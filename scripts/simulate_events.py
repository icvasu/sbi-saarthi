"""
Simulate a demo life event by pushing to Redis Streams.
Usage: python scripts/simulate_events.py --event salary_jump --customer demo_priya
"""
import asyncio
import argparse
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))

import redis.asyncio as aioredis
from core.config import settings


DEMO_CUSTOMERS = {
    "demo_priya": "CUSTOMER_ID_FROM_SEED",  # Replace after seeding
}

EVENT_PAYLOADS = {
    "salary_jump": {
        "amount": "118000",
        "transaction_type": "credit",
        "description": "SALARY CREDIT - NEW EMPLOYER",
        "channel": "net_banking",
    },
    "final_emi": {
        "amount": "22000",
        "transaction_type": "credit",
        "description": "FINAL EMI SETTLEMENT",
        "channel": "net_banking",
    },
    "large_outflow": {
        "amount": "350000",
        "transaction_type": "debit",
        "description": "NEFT TRANSFER - WEDDING VENUE",
        "channel": "net_banking",
    },
}


async def simulate(customer_id: str, event_type: str):
    r = await aioredis.from_url(settings.redis_url, decode_responses=True)
    payload = EVENT_PAYLOADS.get(event_type, EVENT_PAYLOADS["salary_jump"])
    payload["customer_id"] = customer_id

    msg_id = await r.xadd("transactions", payload)
    print(f"[simulate] Pushed {event_type} event for customer {customer_id}")
    print(f"[simulate] Message ID: {msg_id}")
    print(f"[simulate] Signal agent will process this within ~2 seconds.")
    await r.aclose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--event", default="salary_jump", choices=list(EVENT_PAYLOADS.keys()))
    parser.add_argument("--customer", required=True, help="Customer UUID")
    args = parser.parse_args()
    asyncio.run(simulate(args.customer, args.event))
