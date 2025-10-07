from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database.base import Base


class BillingEvent(Base):
    __tablename__ = "billing_events"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    subscription_id = Column(Integer, ForeignKey("subscriptions.id"))
    event_type = Column(String(50), nullable=False)
    old_plan_id = Column(Integer, ForeignKey("plans.id"))
    new_plan_id = Column(Integer, ForeignKey("plans.id"))
    lago_event_id = Column(String(255))
    event_metadata = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    user = relationship("User")
    subscription = relationship("Subscription")
    old_plan = relationship("Plan", foreign_keys=[old_plan_id])
    new_plan = relationship("Plan", foreign_keys=[new_plan_id])
