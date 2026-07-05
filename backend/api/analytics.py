from fastapi import APIRouter, Depends
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from models.models import LifeEvent, Conversation, Application, AgentMetric

router = APIRouter()


@router.get("/funnel")
async def get_funnel(db: AsyncSession = Depends(get_db)):
    """Return conversion funnel metrics for the analytics dashboard."""
    detected = await db.scalar(select(func.count(LifeEvent.id)))
    engaged = await db.scalar(
        select(func.count(LifeEvent.id)).where(LifeEvent.status.in_(["engaged", "converted"]))
    )
    converted = await db.scalar(
        select(func.count(LifeEvent.id)).where(LifeEvent.status == "converted")
    )
    applications = await db.scalar(select(func.count(Application.id)))
    completed_convs = await db.scalar(
        select(func.count(Conversation.id)).where(Conversation.status == "completed")
    )

    return {
        "detected": detected or 0,
        "engaged": engaged or 0,
        "converted": converted or 0,
        "applications_submitted": applications or 0,
        "conversations_completed": completed_convs or 0,
        "engagement_rate": round((engaged / detected * 100) if detected else 0, 1),
        "conversion_rate": round((converted / detected * 100) if detected else 0, 1),
    }


@router.get("/cost")
async def get_cost_metrics(db: AsyncSession = Depends(get_db)):
    """Return AI cost and performance metrics."""
    result = await db.execute(
        select(
            AgentMetric.agent_type,
            func.avg(AgentMetric.latency_ms).label("avg_latency"),
            func.sum(AgentMetric.cost_usd).label("total_cost"),
            func.count(AgentMetric.id).label("call_count"),
        ).group_by(AgentMetric.agent_type)
    )
    rows = result.fetchall()

    return {
        "by_agent": [
            {
                "agent_type": r.agent_type,
                "avg_latency_ms": round(r.avg_latency or 0),
                "total_cost_usd": float(r.total_cost or 0),
                "call_count": r.call_count,
            }
            for r in rows
        ]
    }
