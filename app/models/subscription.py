import enum
from datetime import datetime

from sqlalchemy import Column, DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database.base import Base


class SubscriptionStatus(str, enum.Enum):
    ACTIVE = "active"
    CANCELLED = "cancelled"
    PAUSED = "paused"


class Subscription(Base):
    __tablename__ = "subscriptions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    plan_id = Column(Integer, ForeignKey("plans.id"))
    lago_subscription_id = Column(String, unique=True, nullable=True)
    status = Column(Enum(SubscriptionStatus), default=SubscriptionStatus.ACTIVE)
    start_date = Column(DateTime, default=datetime.utcnow, nullable=False)
    end_date = Column(DateTime, nullable=True)
    trial_ends_at = Column(DateTime, nullable=True)
    next_billing_date = Column(DateTime, nullable=True)
    cancelled_at = Column(DateTime, nullable=True)
    cancellation_reason = Column(Text, nullable=True)

    remaining_tokens = Column(Integer, nullable=False, default=0)
    remaining_operations = Column(Integer, nullable=False, default=0)

    user = relationship("User", back_populates="subscriptions")
    plan = relationship("Plan")

    def __init__(self, user_id, plan_id, lago_subscription_id=None):
        self.user_id = user_id
        self.plan_id = plan_id
        self.lago_subscription_id = lago_subscription_id

        if self.plan:
            self.remaining_tokens = getattr(self.plan, "initial_tokens", 0)
            self.remaining_operations = getattr(self.plan, "initial_operations", 0)
        else:
            self.remaining_tokens = 0
            self.remaining_operations = 0
