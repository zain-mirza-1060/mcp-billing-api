import enum
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Enum, Integer, String
from sqlalchemy.orm import relationship

from app.database.base import Base


def utc_now():
    return datetime.now(timezone.utc)


class UserStatus(str, enum.Enum):
    PENDING = "pending"
    VERIFIED = "verified"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True)
    password = Column(String)
    lago_customer_id = Column(String, unique=True, nullable=True)
    refresh_token = Column(String, nullable=True)
    status = Column(Enum(UserStatus), default=UserStatus.PENDING)
    created_at = Column(DateTime, default=utc_now, nullable=False)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    # Relationships
    subscriptions = relationship("Subscription", back_populates="user")
    token_balance = relationship("TokenBalance", back_populates="user", uselist=False)
    invoices = relationship("Invoice", back_populates="user")
