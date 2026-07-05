from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from models.models import Conversation, Message, Customer, LifeEvent
from agents.onboarding_agent import process_customer_message
from agents.engagement_agent import generate_outreach_message

router = APIRouter()


class MessageRequest(BaseModel):
    message: str


class StartConversationRequest(BaseModel):
    customer_id: str
    life_event_id: str
    channel: str = "whatsapp"


@router.post("/")
async def start_conversation(
    req: StartConversationRequest,
    db: AsyncSession = Depends(get_db),
):
    """Start a new Saarthi conversation for a life event."""
    customer = await db.get(Customer, req.customer_id)
    life_event = await db.get(LifeEvent, req.life_event_id)

    if not customer or not life_event:
        raise HTTPException(status_code=404, detail="Customer or life event not found")

    conversation = Conversation(
        customer_id=req.customer_id,
        life_event_id=req.life_event_id,
        channel=req.channel,
        status="open",
    )
    db.add(conversation)
    await db.commit()
    await db.refresh(conversation)

    return {"conversation_id": conversation.id}


@router.post("/{conversation_id}/message")
async def send_message(
    conversation_id: str,
    req: MessageRequest,
    db: AsyncSession = Depends(get_db),
):
    """Process a customer message in an ongoing conversation."""
    conversation = await db.get(Conversation, conversation_id)
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    customer = await db.get(Customer, conversation.customer_id)
    life_event = await db.get(LifeEvent, conversation.life_event_id)

    # Determine product type from life event
    product_map = {
        "salary_jump": "home_loan",
        "final_emi": "fd",
        "large_outflow": "term_insurance",
        "sip_start": "recurring_deposit",
        "retirement": "fd",
    }
    product_type = product_map.get(life_event.event_type, "home_loan")

    # Save customer message
    customer_msg = Message(
        conversation_id=conversation_id,
        role="customer",
        content=req.message,
        language=customer.preferred_language,
    )
    db.add(customer_msg)

    # Run onboarding agent
    result = await process_customer_message(
        conversation_id=conversation_id,
        customer_message=req.message,
        product_type=product_type,
        language=customer.preferred_language,
    )

    # Save agent reply
    agent_msg = Message(
        conversation_id=conversation_id,
        role="agent",
        content=result["response"],
        language=customer.preferred_language,
    )
    db.add(agent_msg)

    if result["completed"]:
        conversation.status = "completed"

    await db.commit()

    return {
        "response": result["response"],
        "completed": result["completed"],
        "application_id": result.get("application_id"),
    }


@router.get("/{conversation_id}/messages")
async def get_messages(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Return all messages in a conversation."""
    result = await db.execute(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at)
    )
    messages = result.scalars().all()
    return [
        {
            "role": m.role,
            "content": m.content,
            "language": m.language,
            "created_at": m.created_at.isoformat(),
        }
        for m in messages
    ]
