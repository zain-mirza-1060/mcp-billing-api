from datetime import datetime
from enum import Enum
from sqlalchemy import (
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    Enum as SAEnum,
)

from app.database.base import Base


class EventType(str, Enum):
    TOKENS_CONSUMED = "tokens_consumed"
    MCP_OPERATION = "mcp_operation"


class UsageEvent(Base):
    __tablename__ = "usage_events"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    event_type = Column(SAEnum(EventType), nullable=False)
    quantity = Column(Float, nullable=False)
    lago_event_id = Column(String, unique=True, nullable=True)
    event_metadata = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
