from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.plan import Plan

router = APIRouter()


@router.get("/plans", response_model=List[dict])
def get_plans(db: Session = Depends(get_db)):
    """Get all available plans"""
    try:
        plans = db.query(Plan).filter(Plan.is_active == True).all()
        return [
            {
                "id": plan.id,
                "name": plan.name,
                "code": plan.code,
                "description": plan.description,
                "interval": plan.interval,
                "amount_cents": plan.amount_cents,
                "amount_currency": plan.amount_currency,
                "pay_in_advance": plan.pay_in_advance,
                "trial_period": plan.trial_period,
                "plan_type": plan.plan_type,
                "tokens_included": plan.tokens_included,
                "operations_included": plan.operations_included,
                "is_active": plan.is_active,
                "supports_inventory": plan.plan_type in ["usage_based", "hybrid"],
                "supports_translation": plan.plan_type in ["token_based", "hybrid"],
            }
            for plan in plans
        ]
    except Exception as e:
        return {"error": str(e)}


@router.get("/plans/all")
def get_all_plans(db: Session = Depends(get_db)):
    """Get all plans including inactive ones (for debugging/inspection)"""
    plans = db.query(Plan).all()
    return [
        {
            "id": plan.id,
            "name": plan.name,
            "code": plan.code,
            "description": plan.description,
            "lago_id": plan.lago_id,
            "interval": plan.interval,
            "amount_cents": plan.amount_cents,
            "amount_currency": plan.amount_currency,
            "pay_in_advance": plan.pay_in_advance,
            "trial_period": plan.trial_period,
            "plan_type": plan.plan_type,
            "tokens_included": plan.tokens_included,
            "operations_included": plan.operations_included,
            "mcp_operations_metric_id": plan.mcp_operations_metric_id,
            "tokens_consumed_metric_id": plan.tokens_consumed_metric_id,
            "is_active": plan.is_active,
        }
        for plan in plans
    ]


@router.get("/subscriptions/all")
def get_all_subscriptions(db: Session = Depends(get_db)):
    """Get all subscriptions (for debugging/inspection)"""
    from app.models.plan import Plan
    from app.models.subscription import Subscription
    from app.models.user import User

    subscriptions = db.query(Subscription).all()
    return [
        {
            "id": sub.id,
            "user_id": sub.user_id,
            "user_email": (
                db.query(User).filter(User.id == sub.user_id).first().email
                if sub.user_id
                else None
            ),
            "plan_id": sub.plan_id,
            "plan_name": (
                db.query(Plan).filter(Plan.id == sub.plan_id).first().name
                if sub.plan_id
                else None
            ),
            "lago_subscription_id": sub.lago_subscription_id,
            "status": sub.status.value if sub.status else None,
            "start_date": sub.start_date.isoformat() if sub.start_date else None,
            "end_date": sub.end_date.isoformat() if sub.end_date else None,
            "trial_ends_at": (
                sub.trial_ends_at.isoformat() if sub.trial_ends_at else None
            ),
            "next_billing_date": (
                sub.next_billing_date.isoformat() if sub.next_billing_date else None
            ),
            "cancelled_at": sub.cancelled_at.isoformat() if sub.cancelled_at else None,
            "cancellation_reason": sub.cancellation_reason,
        }
        for sub in subscriptions
    ]


@router.get("/billing-events/all")
def get_all_billing_events(db: Session = Depends(get_db)):
    """Get all billing events (for debugging/inspection)"""
    from app.models.billing_event import BillingEvent

    events = db.query(BillingEvent).all()
    return [
        {
            "id": event.id,
            "user_id": event.user_id,
            "subscription_id": event.subscription_id,
            "event_type": event.event_type,
            "old_plan_id": event.old_plan_id,
            "new_plan_id": event.new_plan_id,
            "lago_event_id": event.lago_event_id,
            "event_metadata": event.event_metadata,
            "created_at": event.created_at.isoformat() if event.created_at else None,
        }
        for event in events
    ]
