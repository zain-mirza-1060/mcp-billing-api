import enum

from sqlalchemy import Boolean, Column, Integer, String, Text

from app.database.base import Base


class PlanType(str, enum.Enum):
    USAGE_BASED = "usage_based"
    TOKEN_BASED = "token_based"
    HYBRID = "hybrid"


class BillingInterval(str, enum.Enum):
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"
    YEARLY = "yearly"


class Plan(Base):
    __tablename__ = "plans"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, nullable=False)
    code = Column(String, unique=True, nullable=False)
    description = Column(String, nullable=True)

    lago_id = Column(String, unique=True, nullable=True)
    interval = Column(String, default="monthly")
    amount_cents = Column(Integer, default=0)
    amount_currency = Column(String, default="USD")
    pay_in_advance = Column(Boolean, default=False)
    trial_period = Column(Integer, default=0)

    plan_type = Column(String, default="usage_based")
    tokens_included = Column(Integer, default=0)
    operations_included = Column(Integer, default=0)

    mcp_operations_metric_id = Column(String, nullable=True)
    tokens_consumed_metric_id = Column(String, nullable=True)

    charges_config = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True)
