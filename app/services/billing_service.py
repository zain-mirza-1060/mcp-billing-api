import logging
from datetime import datetime
from typing import Optional

import requests
from sqlalchemy.orm import Session

from app.models.plan import Plan
from app.models.subscription import Subscription
from app.models.token_balance import TokenBalance
from app.models.usage_event import UsageEvent
from app.models.user import User
from environments.config import settings

logger = logging.getLogger(__name__)


class BillingService:
    def __init__(self):
        self.lago_api_url = settings.LAGO_API_URL
        self.lago_api_key = settings.LAGO_API_KEY
        self.headers = {
            "Authorization": f"Bearer {self.lago_api_key}",
            "Content-Type": "application/json",
        }

    def track_usage_event(
        self,
        db: Session,
        user_id: int,
        event_type: str,
        quantity: float,
        metadata: Optional[dict] = None,
    ):
        """Track a usage event - Lago first, then local DB backup"""
        try:
            # Get user and their Lago customer ID
            user = db.query(User).filter(User.id == user_id).first()
            if not user or not user.lago_customer_id:
                raise Exception("User or Lago customer ID not found")

            # PRIMARY: Send to Lago first
            lago_event_id = self._send_to_lago(
                user.lago_customer_id, event_type, quantity, metadata
            )

            # SECONDARY: Create local backup record
            usage_event = UsageEvent(
                user_id=user_id,
                event_type=event_type,
                quantity=quantity,
                event_metadata=str(metadata) if metadata else None,
                lago_event_id=lago_event_id,
            )
            db.add(usage_event)
            db.commit()
            db.refresh(usage_event)

            return usage_event

        except Exception as e:
            db.rollback()
            raise Exception(f"Failed to track usage event: {str(e)}")

    def track_mcp_operation(self, db: Session, user_id: int, operation_count: int = 1):
        """Track MCP operation usage"""
        return self.track_usage_event(
            db=db,
            user_id=user_id,
            event_type="mcp_operations",
            quantity=operation_count,
            metadata={"operation_type": "translation"},
        )

    def track_token_consumption(self, db: Session, user_id: int, token_count: int):
        """Track token consumption"""
        return self.track_usage_event(
            db=db,
            user_id=user_id,
            event_type="tokens_consumed",
            quantity=token_count,
            metadata={"consumption_type": "translation"},
        )

    def _send_to_lago(
        self,
        customer_id: str,
        event_type: str,
        quantity: float,
        metadata: Optional[dict] = None,
    ):
        """Send usage event to Lago API"""
        if not self.lago_api_url or not self.lago_api_key:
            logger.warning("Lago API not configured, returning mock event ID")
            return (
                f"mock_event_{event_type}_{quantity}_{int(datetime.now().timestamp())}"
            )

        payload = {
            "event": {
                "transaction_id": f"{customer_id}_{event_type}_{quantity}_{int(datetime.now().timestamp())}",
                "external_customer_id": customer_id,
                "code": event_type,
                "properties": {"quantity": quantity, **(metadata or {})},
            }
        }

        try:
            response = requests.post(
                f"{self.lago_api_url}/events",
                json=payload,
                headers=self.headers,
                timeout=15,
            )
            response.raise_for_status()

            data = response.json()
            lago_event_id = data.get("event", {}).get("lago_id")

            if lago_event_id:
                logger.info(
                    f"Successfully sent event to Lago: {event_type}, quantity: {quantity}, lago_id: {lago_event_id}"
                )
                return lago_event_id
            else:
                logger.warning(
                    f"Lago API response missing lago_id, using transaction_id"
                )
                return payload["event"]["transaction_id"]

        except requests.exceptions.RequestException as e:
            logger.error(f"Lago API error: {e}")
            # Return transaction_id as fallback
            return payload["event"]["transaction_id"]

    def check_user_limits(self, db: Session, user_id: int) -> dict:
        """Check if user has exceeded their plan limits"""
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            return {"error": "User not found"}

        # Get user's current plan
        subscription = (
            db.query(Subscription).filter(Subscription.user_id == user_id).first()
        )
        if not subscription:
            return {"error": "No active subscription"}

        plan = db.query(Plan).filter(Plan.id == subscription.plan_id).first()
        if not plan:
            return {"error": "Plan not found"}

        # Check usage-based limits
        if plan.plan_type == "usage_based":
            # Get current month usage
            from datetime import datetime, timedelta

            month_start = datetime.utcnow().replace(
                day=1, hour=0, minute=0, second=0, microsecond=0
            )

            usage_events = (
                db.query(UsageEvent)
                .filter(
                    UsageEvent.user_id == user_id,
                    UsageEvent.event_type == "mcp_operations",
                    UsageEvent.created_at >= month_start,
                )
                .all()
            )

            total_operations = sum(event.quantity for event in usage_events)

            # You can add limits to your Plan model
            free_limit = 100
            return {
                "plan_type": "usage_based",
                "current_usage": total_operations,
                "limit": free_limit,
                "remaining": max(0, free_limit - total_operations),
                "exceeded": total_operations >= free_limit,
            }

        # Check token-based limits
        elif plan.plan_type == "token_based":
            token_balance = (
                db.query(TokenBalance).filter(TokenBalance.user_id == user_id).first()
            )
            if not token_balance:
                return {"error": "No token balance found"}

            return {
                "plan_type": "token_based",
                "current_balance": token_balance.balance,
                "total_purchased": token_balance.total_purchased,
                "total_consumed": token_balance.total_consumed,
                "exceeded": token_balance.balance <= 0,
            }

        return {"error": "Unknown plan type"}

    def consume_tokens(self, db: Session, user_id: int, token_count: int) -> bool:
        """Consume tokens for a user"""
        try:
            token_balance = (
                db.query(TokenBalance).filter(TokenBalance.user_id == user_id).first()
            )
            if not token_balance:
                # Create token balance if it doesn't exist
                token_balance = TokenBalance(
                    user_id=user_id, balance=0, total_purchased=0, total_consumed=0
                )
                db.add(token_balance)

            if token_balance.balance < token_count:
                return False  # Insufficient tokens

            # Update balance
            token_balance.balance -= token_count
            token_balance.total_consumed += token_count
            db.commit()

            # Track consumption
            self.track_token_consumption(db, user_id, token_count)

            return True

        except Exception as e:
            db.rollback()
            print(f"Error consuming tokens: {e}")
            return False

    def add_tokens(self, db: Session, user_id: int, token_count: int) -> bool:
        """Add tokens to user's balance (when they purchase a token pack)"""
        try:
            token_balance = (
                db.query(TokenBalance).filter(TokenBalance.user_id == user_id).first()
            )
            if not token_balance:
                token_balance = TokenBalance(
                    user_id=user_id, balance=0, total_purchased=0, total_consumed=0
                )
                db.add(token_balance)

            token_balance.balance += token_count
            token_balance.total_purchased += token_count
            db.commit()

            return True

        except Exception as e:
            db.rollback()
            print(f"Error adding tokens: {e}")
            return False
