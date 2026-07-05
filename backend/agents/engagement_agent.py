"""
Engagement Agent — RAG + Multilingual LLM
Generates hyper-personalized outreach messages grounded in SBI product data.
"""
from anthropic import AsyncAnthropic
from core.config import settings
from rag.retriever import retrieve_product_context

client = AsyncAnthropic(api_key=settings.anthropic_api_key)

SYSTEM_TEMPLATE = """You are Saarthi, SBI's proactive AI relationship manager. You write warm, brief outreach messages to customers at key life moments.

CRITICAL RULES:
1. Write ONLY in {language}. If Hindi, use Devanagari script.
2. confidence_score {confidence:.2f}:
   - ≥ 0.90: reference the life event specifically (e.g. "your salary increase")
   - 0.70-0.89: reference softly ("some positive changes in your account")
3. ALL rates and amounts MUST come from the <product_kb> section. If not in KB, omit entirely.
4. 80-100 words maximum. Shorter is better.
5. End with ONE call-to-action: "Reply YES to check eligibility" — nothing else.
6. Tone: warm, human, direct. Use first name only. Never "Dear Valued Customer."
7. No competitor mentions.

OUTPUT: Message text only. No JSON, no explanation."""


async def generate_outreach_message(
    customer_name: str,
    preferred_language: str,
    life_event_type: str,
    confidence_score: float,
    product_recommendation: str,
    message_context: str,
) -> str:
    """Generate a personalized WhatsApp/YONO message grounded in RAG-retrieved product data."""

    # Retrieve relevant product knowledge
    product_kb = await retrieve_product_context(product_recommendation, life_event_type)

    system_prompt = SYSTEM_TEMPLATE.format(
        language=preferred_language,
        confidence=confidence_score,
    )

    user_content = f"""Customer Name: {customer_name}
Life Event: {life_event_type}
Confidence: {confidence_score}
Product to Offer: {product_recommendation}
Emotional Context: {message_context}

<product_kb>
{product_kb if product_kb else "No specific product data retrieved — omit all rates and amounts."}
</product_kb>

Write the personalized outreach message now."""

    response = await client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=300,
        system=system_prompt,
        messages=[{"role": "user", "content": user_content}],
    )

    message_text = response.content[0].text.strip()
    return message_text


LANGUAGE_DISPLAY = {
    "hindi": "Hindi (Devanagari)",
    "english": "English",
    "tamil": "Tamil",
    "telugu": "Telugu",
    "bengali": "Bengali",
    "marathi": "Marathi",
}
