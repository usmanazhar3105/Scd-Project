import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class TraceIndex(Base):
    __tablename__ = "traces_index"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    run_id = Column(String(128), index=True, nullable=False)
    step_id = Column(String(128), nullable=False)
    parent_step = Column(String(128), nullable=True)
    agent = Column(String(64), index=True, nullable=False)
    kind = Column(String(32), nullable=False, default="llm")
    tool = Column(String(64), nullable=True)
    input_data = Column(Text, nullable=True)
    output_data = Column(Text, nullable=True)
    tokens_in = Column(Integer, default=0)
    tokens_out = Column(Integer, default=0)
    cost_usd = Column(Float, default=0.0)
    latency_ms = Column(Float, default=0.0)
    retries = Column(Integer, default=0)
    model = Column(String(64), nullable=True)
    cache_hit = Column(Boolean, default=False)
    error = Column(Text, nullable=True)
    ts = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
