"""
Qualification Agent — Claude tool_use
Autonomously selects the best SBI product for a detected life event.
"""
import json
import time
from anthropic import AsyncAnthropic

from core.config import settings
from models.models import Customer, LifeEvent, ProductRecommendation

client = AsyncAnthropic(api_key=settings.anthropic_api_key)

TOOLS = [
    {
        "name": "check_existing_products",
        "description": "Returns the list of SBI products the customer already holds. Always call this first to avoid re-selling.",
        "input_schema": {
            "type": "object",
            "properties": {
                "customer_id": {"type": "string", "description": "The customer UUID"}
            },
            "required": ["customer_id"]
        }
    },
    {
        "name": "get_credit_score",
        "description": "Returns the customer's credit bureau score. Scores below 650 disqualify home loans and credit cards.",
        "input_schema": {
            "type": "object",
            "properties": {
                "customer_id": {"type": "string"}
            },
            "required": ["customer_id"]
        }
    },
    {
        "name": "get_product_eligibility",
        "description": "Returns eligibility status and maximum amount for a specific SBI product.",
        "input_schema": {
            "type": "object",
            "properties": {
                "customer_id": {"type": "string"},
                "product_type": {
                    "type": "string",
                    "enum": ["home_loan", "fd", "recurring_deposit", "term_insurance", "credit_card", "personal_loan"]
                }
            },
            "required": ["customer_id", "product_type"]
        }
    }
]

SYSTEM_PROMPT = """You are an SBI Credit Analyst AI. Given a detected life event and customer ID, determine the single best SBI product to offer.

DECISION PROCESS:
1. ALWAYS call check_existing_products first. Never recommend a product the customer already holds.
2. Call get_credit_score. Score < 650 → disqualify home_loan and credit_card.
3. Call get_product_eligibility for your top 2 product candidates.
4. Select the product with highest eligibility AND strongest fit to the life event.

OUTPUT (strict JSON, no other text):
{
  "primary_product": "home_loan"|"fd"|"recurring_deposit"|"term_insurance"|"credit_card"|null,
  "confidence_score": 0.00-1.00,
  "rationale": "2 sentences: why this product fits this life event for this customer",
  "message_context": "3-5 words capturing emotional angle (e.g. 'new home new chapter')",
  "suppress": false
}

RULES:
- confidence_score below 0.70 → primary_product: null, suppress: true
- Never state specific interest rates (retrieved separately)
- Recommend exactly one product
- If opted_out → suppress: true immediately, no tool calls"""


async def _execute_tool(tool_name: str, tool_input: dict, customer: Customer) -> dict:
    """Mock tool implementations — replace with real SBI API calls in production."""
    if tool_name == "check_existing_products":
        # Mock: customers created in demo have no products by default
        return {"products": [], "customer_id": tool_input["customer_id"]}

    if tool_name == "get_credit_score":
        # Mock score based on customer's account age and digital score
        score = 650 + (customer.digital_score * 2)
        return {"score": min(score, 850), "bureau": "CIBIL"}

    if tool_name == "get_product_eligibility":
        product = tool_input["product_type"]
        mock_eligibility = {
            "home_loan": {"eligible": True, "max_amount": 8000000},
            "fd": {"eligible": True, "max_amount": None},
            "recurring_deposit": {"eligible": True, "max_amount": None},
            "term_insurance": {"eligible": True, "max_amount": 10000000},
            "credit_card": {"eligible": True, "max_amount": 200000},
            "personal_loan": {"eligible": True, "max_amount": 1500000},
        }
        return mock_eligibility.get(product, {"eligible": False, "max_amount": None})

    return {}


async def qualify_life_event(life_event: LifeEvent, customer: Customer) -> dict | None:
    """Run the qualification agent — returns recommendation dict or None if suppressed."""
    if customer.opted_out:
        return None

    user_message = f"""Customer ID: {customer.id}
Life Event Detected: {life_event.event_type}
Confidence: {life_event.confidence_score}
Signal Details: {json.dumps(life_event.signal_data, indent=2)}
Customer Language: {customer.preferred_language}
Account age: {customer.created_at}

Determine the best SBI product to offer this customer given this life event."""

    messages = [{"role": "user", "content": user_message}]
    tool_results = []
    reasoning_trace = []
    t0 = time.time()

    # Agentic loop — model decides tool calls
    while True:
        response = await client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            tools=TOOLS,
            messages=messages,
        )

        reasoning_trace.append({
            "stop_reason": response.stop_reason,
            "content_types": [b.type for b in response.content],
        })

        if response.stop_reason == "end_turn":
            # Extract JSON from final message
            for block in response.content:
                if hasattr(block, "text"):
                    try:
                        result = json.loads(block.text)
                        result["latency_ms"] = int((time.time() - t0) * 1000)
                        result["reasoning_trace"] = reasoning_trace
                        result["tokens_input"] = response.usage.input_tokens
                        result["tokens_output"] = response.usage.output_tokens
                        return result
                    except json.JSONDecodeError:
                        pass
            return None

        if response.stop_reason != "tool_use":
            break

        # Process tool calls
        messages.append({"role": "assistant", "content": response.content})
        tool_result_content = []

        for block in response.content:
            if block.type == "tool_use":
                tool_output = await _execute_tool(block.name, block.input, customer)
                reasoning_trace.append({
                    "tool_called": block.name,
                    "input": block.input,
                    "output": tool_output,
                })
                tool_result_content.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": json.dumps(tool_output),
                })

        messages.append({"role": "user", "content": tool_result_content})

    return None
