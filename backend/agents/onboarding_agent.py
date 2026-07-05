"""
Onboarding Agent — Conversational KYC
Multi-turn conversation that collects and validates KYC fields, then submits the application.
"""
import json
import re
import uuid
from datetime import datetime
from anthropic import AsyncAnthropic
from core.config import settings
from core.redis import get_redis

client = AsyncAnthropic(api_key=settings.anthropic_api_key)

KYC_FIELDS = {
    "home_loan": ["full_name", "date_of_birth", "pan_number", "monthly_income",
                  "employment_type", "property_city", "loan_amount_needed", "tenure_years"],
    "fd": ["full_name", "pan_number", "deposit_amount", "tenure_months", "nominee_name"],
    "term_insurance": ["full_name", "date_of_birth", "pan_number", "annual_income", "sum_assured_needed"],
    "credit_card": ["full_name", "date_of_birth", "pan_number", "monthly_income", "employment_type"],
}

SYSTEM_PROMPT = """You are Saarthi, SBI's digital onboarding assistant collecting KYC information for a {product_type} application.

FIELDS COLLECTED SO FAR: {collected_fields}
NEXT FIELD NEEDED: {next_field}
REMAINING FIELDS: {remaining_fields}

RULES:
1. Ask for EXACTLY ONE field per message — the NEXT FIELD NEEDED above.
2. Validate what the customer says:
   - PAN: must match pattern [A-Z]{{5}}[0-9]{{4}}[A-Z]
   - DOB: customer must be 21-65 years old
   - Amounts/income: must be a number; ask to clarify if text given
3. If invalid, explain once, then re-ask the same field.
4. Never ask for a field already collected.
5. After ALL fields collected, show summary and ask customer to confirm with YES.
6. On YES confirmation: output EXACTLY this JSON (and nothing else):
   {{"action": "submit", "data": {{...all collected fields...}}}}
7. Max 35 words per message. Conversational, not formal.
8. If asked "are you an AI?" → "I'm Saarthi, SBI's digital assistant."

Current language: {language}. Write all messages in this language."""


def validate_pan(pan: str) -> bool:
    return bool(re.match(r'^[A-Z]{5}[0-9]{4}[A-Z]$', pan.strip().upper()))


def validate_age(dob_str: str) -> bool:
    try:
        formats = ["%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d %b %Y"]
        dob = None
        for fmt in formats:
            try:
                dob = datetime.strptime(dob_str.strip(), fmt)
                break
            except ValueError:
                continue
        if not dob:
            return False
        age = (datetime.utcnow() - dob).days / 365.25
        return 21 <= age <= 65
    except Exception:
        return False


async def get_conversation_state(conversation_id: str) -> dict:
    """Load conversation state from Redis."""
    redis = get_redis()
    raw = await redis.get(f"conv:{conversation_id}")
    if raw:
        return json.loads(raw)
    return {"messages": [], "collected": {}, "product_type": None, "language": "hindi"}


async def save_conversation_state(conversation_id: str, state: dict):
    """Persist conversation state to Redis with 7-day TTL."""
    redis = get_redis()
    await redis.setex(f"conv:{conversation_id}", 604800, json.dumps(state))


async def process_customer_message(
    conversation_id: str,
    customer_message: str,
    product_type: str,
    language: str = "hindi",
) -> dict:
    """
    Process one customer message turn.
    Returns: {response: str, completed: bool, application_id: str | None}
    """
    state = await get_conversation_state(conversation_id)
    state["product_type"] = product_type
    state["language"] = language

    required_fields = KYC_FIELDS.get(product_type, [])
    collected = state.get("collected", {})
    remaining = [f for f in required_fields if f not in collected]
    next_field = remaining[0] if remaining else None

    # Add customer message to history
    state["messages"].append({"role": "user", "content": customer_message})

    if not next_field and customer_message.strip().upper() in ("YES", "हाँ", "ஆம்", "అవును"):
        # All fields collected and customer confirmed — submit
        application_id = f"SBI-2026-{product_type.upper()[:2]}-{str(uuid.uuid4())[:8].upper()}"
        await save_conversation_state(conversation_id, state)
        return {
            "response": f"Your application has been submitted! Application ID: {application_id}. Our team will contact you within 4 hours. Thank you for choosing SBI!",
            "completed": True,
            "application_id": application_id,
            "collected_data": collected,
        }

    system = SYSTEM_PROMPT.format(
        product_type=product_type,
        collected_fields=json.dumps(collected, ensure_ascii=False),
        next_field=next_field or "NONE — show summary and ask for YES confirmation",
        remaining_fields=remaining[1:] if remaining else [],
        language=language,
    )

    response = await client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=150,
        system=system,
        messages=state["messages"],
    )

    agent_reply = response.content[0].text.strip()

    # Check if model returned submit action
    if agent_reply.startswith('{"action": "submit"'):
        try:
            action = json.loads(agent_reply)
            application_id = f"SBI-2026-{product_type.upper()[:2]}-{str(uuid.uuid4())[:8].upper()}"
            state["messages"].append({"role": "assistant", "content": f"Application {application_id} submitted!"})
            await save_conversation_state(conversation_id, state)
            return {
                "response": f"Application submitted! ID: {application_id}. We'll contact you within 4 hours.",
                "completed": True,
                "application_id": application_id,
                "collected_data": action.get("data", {}),
            }
        except json.JSONDecodeError:
            pass

    # Extract any field value from customer message and store it
    if next_field and customer_message.strip():
        raw_value = customer_message.strip()
        valid = True
        if next_field == "pan_number":
            valid = validate_pan(raw_value)
            if valid:
                raw_value = raw_value.upper()
        elif next_field == "date_of_birth":
            valid = validate_age(raw_value)

        if valid:
            collected[next_field] = raw_value
            state["collected"] = collected

    state["messages"].append({"role": "assistant", "content": agent_reply})
    await save_conversation_state(conversation_id, state)

    return {
        "response": agent_reply,
        "completed": False,
        "application_id": None,
        "collected_data": collected,
    }
