from pydantic import BaseModel
from typing import Optional


class StartSubscriptionRequest(BaseModel):
    plan_id: int
    start_immediately: bool = True


class UpgradeSubscriptionRequest(BaseModel):
    new_plan_id: int
    effective_date: str = "immediate"


class CancelSubscriptionRequest(BaseModel):
    immediate: bool = True
    reason: Optional[str] = None
