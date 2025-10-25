from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime
from app.models.usage_event import EventType


class UsageEventResponse(BaseModel):
    id: int
    event_type: EventType
    quantity: float
    lago_event_id: Optional[str] = None
    event_metadata: Optional[str] = None
    created_at: datetime


class GetUsageEventsResponse(BaseModel):
    user_id: int
    events: List[UsageEventResponse]
