import logging
from datetime import datetime
from typing import Dict, Optional

from fastapi import HTTPException
from sqlalchemy import and_
from sqlalchemy.orm import Session
from app.models.plan import Plan
from app.models.subscription import Subscription, SubscriptionStatus
from app.models.token_balance import TokenBalance
from app.models.usage_event import UsageEvent, EventType
from app.models.user import User
from app.schemas.mcp_validation import ValidateUserResponse

logger = logging.getLogger(__name__)


class MCPValidationService:
    """Service for validating user access for MCP operations"""

    def __init__(self, db: Session):
        self.db = db

    def validate_user_for_mcp_operation(self, user_id: int) -> ValidateUserResponse:
        """
        Validate user access for MCP operations.
        Returns 200 with success response only if valid.
        Raises 4xx errors for invalid cases.
        """
        logger.info(f"Starting MCP validation for user {user_id}")

        user = self._validate_user_exists(user_id)

        subscription = self._validate_active_subscription(user_id)

        plan = self._get_plan_details(subscription.plan_id)

        if plan.plan_type == "usage_based":
            return self._check_usage_based_limits(user_id, plan)
        elif plan.plan_type == "token_based":
            return self._check_token_based_limits(user_id, plan)
        elif plan.plan_type == "hybrid":
            return self._check_hybrid_limits(user_id, plan)
        else:
            raise HTTPException(
                status_code=400,
                detail=f"Unknown plan type '{plan.plan_type}' for user {user_id}",
            )

    def _validate_user_exists(self, user_id: int) -> User:
        """Check if user exists"""
        user = self.db.query(User).filter(User.id == user_id).first()
        if not user:
            logger.warning(f"User {user_id} not found")
            raise HTTPException(status_code=404, detail="User does not exist")
        return user

    def _validate_active_subscription(self, user_id: int) -> Subscription:
        """Check for an active subscription"""
        subscription = (
            self.db.query(Subscription)
            .filter(
                Subscription.user_id == user_id,
                Subscription.status == SubscriptionStatus.ACTIVE,
            )
            .first()
        )
        if not subscription:
            logger.warning(f"No active subscription found for user {user_id}")
            raise HTTPException(status_code=403, detail="No active subscription found")
        return subscription

    def _get_plan_details(self, plan_id: int) -> Plan:
        """Get plan details"""
        plan = self.db.query(Plan).filter(Plan.id == plan_id).first()
        if not plan:
            logger.warning(f"Plan {plan_id} not found")
            raise HTTPException(status_code=404, detail="Plan not found")
        return plan

    def _check_usage_based_limits(
        self, user_id: int, plan: Plan
    ) -> ValidateUserResponse:
        """Check usage-based plan limits"""
        month_start = datetime.utcnow().replace(
            day=1, hour=0, minute=0, second=0, microsecond=0
        )

        usage_events = (
            self.db.query(UsageEvent)
            .filter(
                and_(
                    UsageEvent.user_id == user_id,
                    UsageEvent.event_type == "mcp_operations",
                    UsageEvent.created_at >= month_start,
                )
            )
            .all()
        )

        operations_used = sum(event.quantity for event in usage_events)
        remaining_operations = max(0, plan.operations_included - operations_used)

        if remaining_operations <= 0:
            return ValidateUserResponse(
                valid=False,
                error_code="OPERATIONS_LIMIT_EXCEEDED",
                error_message="Monthly operations limit exceeded",
            )

        return ValidateUserResponse(
            valid=True,
            plan_type=plan.plan_type,
            plan_name=plan.name,
            remaining_operations=remaining_operations,
            remaining_tokens=0,
            error_code="SUCCESS",
            error_message="User is valid for usage-based operation",
        )

    def _check_token_based_limits(
        self, user_id: int, plan: Plan
    ) -> ValidateUserResponse:
        """Check token-based plan limits"""
        token_balance = (
            self.db.query(TokenBalance).filter(TokenBalance.user_id == user_id).first()
        )

        if not token_balance:
            return ValidateUserResponse(
                valid=False,
                error_code="NO_TOKEN_BALANCE",
                error_message="No token balance found",
            )

        remaining_tokens = max(0, token_balance.balance)
        if remaining_tokens <= 0:
            return ValidateUserResponse(
                valid=False,
                error_code="NO_TOKENS_REMAINING",
                error_message="No tokens remaining in account",
            )

        return ValidateUserResponse(
            valid=True,
            plan_type=plan.plan_type,
            plan_name=plan.name,
            remaining_tokens=remaining_tokens,
            remaining_operations=0,
            error_code="SUCCESS",
            error_message="User is valid for token-based operation",
        )

    def _check_hybrid_limits(self, user_id: int, plan: Plan) -> ValidateUserResponse:
        """Check hybrid (both token + usage)"""
        # Check operations usage
        month_start = datetime.utcnow().replace(
            day=1, hour=0, minute=0, second=0, microsecond=0
        )

        usage_events = (
            self.db.query(UsageEvent)
            .filter(
                and_(
                    UsageEvent.user_id == user_id,
                    UsageEvent.event_type == EventType.MCP_OPERATION,
                    UsageEvent.created_at >= month_start,
                )
            )
            .all()
        )

        operations_used = sum(event.quantity for event in usage_events)
        remaining_operations = max(0, plan.operations_included - operations_used)

        # Check token balance
        token_balance = (
            self.db.query(TokenBalance).filter(TokenBalance.user_id == user_id).first()
        )

        if not token_balance:
            return ValidateUserResponse(
                valid=False,
                error_code="NO_TOKEN_BALANCE",
                error_message="No token balance found",
            )

        remaining_tokens = max(0, token_balance.balance)

        # For hybrid plans, user needs either tokens OR operations remaining
        if remaining_tokens <= 0 and remaining_operations <= 0:
            return ValidateUserResponse(
                valid=False,
                error_code="NO_TOKENS_OR_OPERATIONS_REMAINING",
                error_message="No tokens or operations remaining",
            )

        return ValidateUserResponse(
            valid=True,
            plan_type=plan.plan_type,
            plan_name=plan.name,
            remaining_operations=remaining_operations,
            remaining_tokens=remaining_tokens,
            error_code="SUCCESS",
            error_message="User is valid for hybrid operation",
        )
