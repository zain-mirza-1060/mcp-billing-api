from sqlalchemy.orm import Session
from fastapi import HTTPException
from datetime import datetime
from sqlalchemy import extract
import requests
import logging

from app.models.user import User
from app.models.token_balance import TokenBalance
from app.models.usage_event import UsageEvent, EventType
from app.models.subscription import Subscription, SubscriptionStatus
from app.models.plan import Plan
from environments.config import settings

logger = logging.getLogger(__name__)


class BillingService:
    def __init__(self, db: Session):
        self.db = db
        self.lago_api_url = settings.LAGO_API_URL
        self.lago_api_key = settings.LAGO_API_KEY
        self.lago_headers = (
            {
                "Authorization": f"Bearer {self.lago_api_key}",
                "Content-Type": "application/json",
            }
            if self.lago_api_key
            else {}
        )

    def track_usage_event(self, user_id: int, event_type: str, quantity: float):
        """Main entry point for tracking a usage event"""
        user = self.db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        subscription = (
            self.db.query(Subscription)
            .filter(
                Subscription.user_id == user_id,
                Subscription.status == SubscriptionStatus.ACTIVE,
            )
            .first()
        )
        if not subscription:
            raise HTTPException(status_code=403, detail="No active subscription found")

        plan = self.db.query(Plan).filter(Plan.id == subscription.plan_id).first()
        if not plan:
            raise HTTPException(status_code=404, detail="Plan not found")

        # Normalize event_type input
        try:
            event_enum = EventType(event_type)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid event_type provided")

        # Handle based on plan type
        if plan.plan_type == "token_based":
            return self._handle_token_based_usage(user_id, event_enum, quantity, plan)
        elif plan.plan_type == "usage_based":
            return self._handle_usage_based_usage(user_id, event_enum, quantity, plan)
        elif plan.plan_type == "hybrid":
            return self._handle_hybrid_usage(user_id, event_enum, quantity, plan)
        else:
            raise HTTPException(
                status_code=400, detail=f"Unknown plan type: {plan.plan_type}"
            )

    def _handle_token_based_usage(
        self, user_id: int, event_type: EventType, quantity: float, plan: Plan
    ):
        """Handle token-based plan usage"""
        if event_type != EventType.TOKENS_CONSUMED:
            raise HTTPException(
                status_code=400, detail="Token-based plans only support tokens_consumed"
            )

        balance = (
            self.db.query(TokenBalance).filter(TokenBalance.user_id == user_id).first()
        )
        if not balance:
            raise HTTPException(status_code=404, detail="Token balance not found")

        if balance.balance <= 0:
            raise HTTPException(status_code=402, detail="No tokens remaining")

        if balance.balance < quantity:
            used_quantity = balance.balance
            balance.total_consumed += used_quantity
            balance.balance = 0
            balance.last_updated = datetime.utcnow()
            self.db.commit()

            self._save_usage_event(user_id, event_type, used_quantity)
            raise HTTPException(status_code=402, detail="Insufficient tokens remaining")

        balance.balance -= quantity
        balance.total_consumed += quantity
        balance.last_updated = datetime.utcnow()
        self.db.commit()

        self._save_usage_event(user_id, event_type, quantity)

        return {
            "success": True,
            "message": "Token usage recorded successfully.",
            "remaining_tokens": balance.balance,
            "remaining_operations": None,
        }

    def _handle_usage_based_usage(
        self, user_id: int, event_type: EventType, quantity: float, plan: Plan
    ):
        """Handle usage-based plan usage"""
        if event_type != EventType.MCP_OPERATION:
            raise HTTPException(
                status_code=400, detail="Usage-based plans only support mcp_operation"
            )

        current_month = datetime.utcnow().month
        current_year = datetime.utcnow().year

        used_operations = (
            self.db.query(UsageEvent)
            .filter(
                UsageEvent.user_id == user_id,
                UsageEvent.event_type == EventType.MCP_OPERATION,
                extract("month", UsageEvent.created_at) == current_month,
                extract("year", UsageEvent.created_at) == current_year,
            )
            .with_entities(UsageEvent.quantity)
            .all()
        )

        total_used = sum(event.quantity for event in used_operations)
        remaining_operations = max(plan.operations_included - total_used, 0)

        if remaining_operations <= 0:
            raise HTTPException(
                status_code=402, detail="Monthly operations limit exceeded"
            )

        if remaining_operations < quantity:
            used_quantity = remaining_operations
            self._save_usage_event(user_id, event_type, used_quantity)
            raise HTTPException(
                status_code=402, detail="Insufficient operations remaining"
            )

        self._save_usage_event(user_id, event_type, quantity)
        remaining_operations = max(remaining_operations - quantity, 0)

        return {
            "success": True,
            "message": "Usage event recorded successfully.",
            "remaining_tokens": None,
            "remaining_operations": remaining_operations,
        }

    def _handle_hybrid_usage(
        self, user_id: int, event_type: EventType, quantity: float, plan: Plan
    ):
        """Handle hybrid plans (both token + usage-based)"""
        balance = (
            self.db.query(TokenBalance).filter(TokenBalance.user_id == user_id).first()
        )
        token_balance = balance.balance if balance else 0

        current_month = datetime.utcnow().month
        current_year = datetime.utcnow().year

        used_operations = (
            self.db.query(UsageEvent)
            .filter(
                UsageEvent.user_id == user_id,
                UsageEvent.event_type == EventType.MCP_OPERATION,
                extract("month", UsageEvent.created_at) == current_month,
                extract("year", UsageEvent.created_at) == current_year,
            )
            .with_entities(UsageEvent.quantity)
            .all()
        )
        total_used_operations = sum(event.quantity for event in used_operations)
        remaining_operations = max(plan.operations_included - total_used_operations, 0)

        if event_type == EventType.MCP_OPERATION:
            if remaining_operations <= 0:
                raise HTTPException(
                    status_code=402, detail="Monthly operations limit exceeded"
                )

            if remaining_operations < quantity:
                used_quantity = remaining_operations
                self._save_usage_event(user_id, event_type, used_quantity)
                raise HTTPException(
                    status_code=402, detail="Insufficient operations remaining"
                )

            self._save_usage_event(user_id, event_type, quantity)
            remaining_operations -= quantity

            return {
                "success": True,
                "message": "Hybrid operation usage recorded successfully.",
                "remaining_tokens": token_balance,
                "remaining_operations": remaining_operations,
            }

        elif event_type == EventType.TOKENS_CONSUMED:
            if token_balance <= 0:
                raise HTTPException(status_code=402, detail="No tokens remaining")

            if token_balance < quantity:
                used_quantity = token_balance
                balance.balance = 0
                balance.total_consumed += used_quantity
                balance.last_updated = datetime.utcnow()
                self.db.commit()
                self._save_usage_event(user_id, event_type, used_quantity)
                raise HTTPException(
                    status_code=402, detail="Insufficient tokens remaining"
                )

            balance.balance -= quantity
            balance.total_consumed += quantity
            balance.last_updated = datetime.utcnow()
            self.db.commit()

            self._save_usage_event(user_id, event_type, quantity)

            return {
                "success": True,
                "message": "Hybrid token usage recorded successfully.",
                "remaining_tokens": balance.balance,
                "remaining_operations": remaining_operations,
            }

    def _save_usage_event(self, user_id: int, event_type: EventType, quantity: float):
        """Save usage event locally & send to Lago"""
        try:
            user = self.db.query(User).filter(User.id == user_id).first()
            if not user:
                logger.error(f"User {user_id} not found for usage event")
                return

            new_event = UsageEvent(
                user_id=user_id,
                event_type=event_type,
                quantity=quantity,
                created_at=datetime.utcnow(),
            )
            self.db.add(new_event)
            self.db.commit()
            self.db.refresh(new_event)

            # Send to Lago
            if user.lago_customer_id and self.lago_api_url and self.lago_api_key:
                lago_event_id = self._send_to_lago(
                    user.lago_customer_id, event_type.value, quantity, new_event.id
                )
                new_event.lago_event_id = lago_event_id
                self.db.commit()

                logger.info(
                    f"Lago event sent: {event_type}, qty={quantity}, lago_id={lago_event_id}"
                )
            else:
                logger.warning(
                    f"Lago not configured or missing lago_customer_id for user {user_id}"
                )

        except Exception as e:
            logger.error(f"Error saving usage event: {str(e)}")
            self.db.rollback()
            raise HTTPException(
                status_code=500, detail=f"Failed to save usage event: {str(e)}"
            )

    def _send_to_lago(
        self,
        customer_id: str,
        event_type: str,
        quantity: float,
        local_event_id: int = None,
    ):
        """Send usage event to Lago API in real-time"""
        if not self.lago_api_url or not self.lago_api_key:
            logger.warning("Lago API not configured, returning mock event ID")
            return (
                f"mock_event_{event_type}_{quantity}_{int(datetime.now().timestamp())}"
            )

        timestamp = int(datetime.now().timestamp())
        transaction_id = f"{customer_id}_{event_type}_{quantity}_{timestamp}_{local_event_id or 'unknown'}"

        payload = {
            "event": {
                "transaction_id": transaction_id,
                "external_customer_id": customer_id,
                "code": event_type,
                "properties": {
                    "quantity": quantity,
                    "local_event_id": local_event_id,
                    "timestamp": timestamp,
                    "source": "mcp_billing_service",
                },
            }
        }

        try:
            response = requests.post(
                f"{self.lago_api_url}/events",
                json=payload,
                headers=self.lago_headers,
                timeout=15,
            )
            response.raise_for_status()
            data = response.json()
            return data.get("event", {}).get("lago_id", transaction_id)
        except requests.exceptions.RequestException as e:
            logger.error(f"Lago API error: {e}")
            return transaction_id
