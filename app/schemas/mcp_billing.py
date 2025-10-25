from pydantic import BaseModel, Field
from typing import Optional
from app.models.usage_event import EventType  # your SQLAlchemy enum


class TrackUsageRequest(BaseModel):
    event_type: EventType = Field(..., example="tokens_consumed")
    quantity: int = Field(..., gt=0, example=3)


class TrackUsageResponse(BaseModel):
    success: bool
    message: str
    remaining_tokens: Optional[float] = None
    remaining_operations: Optional[int] = None
