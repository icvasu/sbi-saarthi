"""
RAG Retriever — pgvector similarity search over SBI product knowledge base.
"""
from sqlalchemy import select, text
from core.database import AsyncSessionLocal
from models.models import ProductKB


async def embed_text(text_input: str) -> list[float]:
    """Generate embedding using OpenAI text-embedding-3-small."""
    try:
        from openai import AsyncOpenAI
        from core.config import settings
        oa = AsyncOpenAI(api_key=settings.openai_api_key)
        response = await oa.embeddings.create(
            model="text-embedding-3-small",
            input=text_input,
        )
        return response.data[0].embedding
    except Exception:
        # Fallback: return zero vector (KB retrieval disabled without API key)
        return [0.0] * 1536


async def retrieve_product_context(product_type: str, life_event: str, top_k: int = 4) -> str:
    """
    Retrieve relevant SBI product KB chunks via pgvector cosine similarity.
    Only returns chunks above similarity threshold 0.78 to prevent off-topic noise.
    """
    query = f"SBI {product_type} interest rate eligibility criteria benefits {life_event}"
    embedding = await embed_text(query)

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            text("""
                SELECT chunk_text,
                       1 - (embedding <=> :embedding::vector) AS similarity
                FROM product_kb
                WHERE product_type = :product_type
                ORDER BY embedding <=> :embedding::vector
                LIMIT :top_k
            """),
            {
                "embedding": str(embedding),
                "product_type": product_type,
                "top_k": top_k,
            }
        )
        rows = result.fetchall()

    relevant = [row.chunk_text for row in rows if row.similarity > 0.78]

    if not relevant:
        return ""

    return "\n\n---\n\n".join(relevant)
