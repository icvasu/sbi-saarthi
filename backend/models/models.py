import uuid
from datetime import datetime, timedelta
from sqlalchemy import (
    Column, String, Boolean, Integer, Float, DateTime,
    ForeignKey, Text, Numeric
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from pgvector.sqlalchemy import Vector
from core.database import Base


def new_uuid():
    return str(uuid.uuid4())


class Customer(Base):
    __tablename__ = "customers"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    account_number = Column(String(18), unique=True, nullable=False)
    name = Column(String(100), nullable=False)
    preferred_language = Column(String(20), default="hindi")
    risk_profile = Column(String(20), default="medium")
    digital_score = Column(Integer, default=0)
    opted_out = Column(Boolean, default=False)
    last_contacted_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    transactions = relationship("Transaction", back_populates="customer")
    life_events = relationship("LifeEvent", back_populates="customer")


class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    customer_id = Column(UUID(as_uuid=False), ForeignKey("customers.id"), nullable=False)
    amount = Column(Numeric(15, 2), nullable=False)
    transaction_type = Column(String(20), nullable=False)  # credit / debit
    merchant_category = Column(String(50))
    description = Column(Text)
    channel = Column(String(20))  # atm / upi / net_banking / branch
    created_at = Column(DateTime, default=datetime.utcnow)

    customer = relationship("Customer", back_populates="transactions")


class LifeEvent(Base):
    __tablename__ = "life_events"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    customer_id = Column(UUID(as_uuid=False), ForeignKey("customers.id"), nullable=False)
    event_type = Column(String(50), nullable=False)  # salary_jump / final_emi / marriage / baby / retirement
    confidence_score = Column(Float)
    signal_data = Column(JSONB)
    status = Column(String(20), default="detected")  # detected/qualified/engaged/converted/rejected
    detected_at = Column(DateTime, default=datetime.utcnow)

    @property
    def expires_at(self):
        return self.detected_at + timedelta(days=15)

    customer = relationship("Customer", back_populates="life_events")
    conversations = relationship("Conversation", back_populates="life_event")


class ProductRecommendation(Base):
    __tablename__ = "product_recommendations"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    life_event_id = Column(UUID(as_uuid=False), ForeignKey("life_events.id"))
    primary_product = Column(String(50))
    confidence_score = Column(Float)
    rationale = Column(Text)
    llm_reasoning = Column(JSONB)
    created_at = Column(DateTime, default=datetime.utcnow)


class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    customer_id = Column(UUID(as_uuid=False), ForeignKey("customers.id"))
    life_event_id = Column(UUID(as_uuid=False), ForeignKey("life_events.id"))
    channel = Column(String(20), nullable=False)
    status = Column(String(20), default="open")
    started_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)

    life_event = relationship("LifeEvent", back_populates="conversations")
    messages = relationship("Message", back_populates="conversation")


class Message(Base):
    __tablename__ = "messages"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    conversation_id = Column(UUID(as_uuid=False), ForeignKey("conversations.id"))
    role = Column(String(10), nullable=False)  # agent / customer
    content = Column(Text, nullable=False)
    language = Column(String(20))
    created_at = Column(DateTime, default=datetime.utcnow)

    conversation = relationship("Conversation", back_populates="messages")


class Application(Base):
    __tablename__ = "applications"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    customer_id = Column(UUID(as_uuid=False), ForeignKey("customers.id"))
    conversation_id = Column(UUID(as_uuid=False), ForeignKey("conversations.id"))
    product_type = Column(String(50), nullable=False)
    extracted_data = Column(JSONB)
    status = Column(String(20), default="submitted")
    submitted_at = Column(DateTime, default=datetime.utcnow)


class ProductKB(Base):
    __tablename__ = "product_kb"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    product_type = Column(String(50))
    chunk_text = Column(Text, nullable=False)
    embedding = Column(Vector(1536))
    source_document = Column(String(200))
    updated_at = Column(DateTime, default=datetime.utcnow)


class AgentMetric(Base):
    __tablename__ = "agent_metrics"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    life_event_id = Column(UUID(as_uuid=False), ForeignKey("life_events.id"))
    agent_type = Column(String(30))
    latency_ms = Column(Integer)
    tokens_input = Column(Integer)
    tokens_output = Column(Integer)
    cost_usd = Column(Numeric(8, 6))
    created_at = Column(DateTime, default=datetime.utcnow)
