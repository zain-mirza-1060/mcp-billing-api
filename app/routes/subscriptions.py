from typing import Optional
import requests
from environments.config import settings
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.schemas.mcp_subscription import (
    StartSubscriptionRequest,
    UpgradeSubscriptionRequest,
)
from app.database.connection import get_db
from app.services.subscription_service import SubscriptionManager
from app.utils.auth import get_current_user
from app.models import User

router = APIRouter()

LAGO_BASE_URL = settings.LAGO_API_URL
LAGO_API_KEY = settings.LAGO_API_KEY


@router.get("/billing/subscriptions")
def get_subscription_summary(
    current_user: dict = Depends(get_current_user), db: Session = Depends(get_db)
):
    """
    Get current user's subscription summary

    **Authentication Required**: Yes (Bearer token)

    Returns:
    - Current subscription details
    - Plan information
    - Usage statistics
    - Available plans for upgrade/downgrade
    """
    try:
        subscription_manager = SubscriptionManager(db)
        result = subscription_manager.get_user_subscription_summary(current_user["id"])

        if "error" in result:
            raise HTTPException(status_code=404, detail=result["error"])

        return result

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/billing/subscriptions/start")
def start_subscription(
    request: StartSubscriptionRequest,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Start a new subscription

    **Authentication Required**: Yes (Bearer token)

    Parameters:
    - plan_id: ID of the plan to subscribe to
    - start_immediately: Whether to start immediately or wait for trial

    Returns:
    - Success status
    - Subscription ID
    - Plan name
    - Trial and billing dates
    """
    try:
        subscription_manager = SubscriptionManager(db)
        result = subscription_manager.start_subscription(
            current_user["id"], request.plan_id, request.start_immediately
        )

        if "error" in result:
            raise HTTPException(status_code=400, detail=result["error"])

        return result

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/billing/subscriptions/upgrade")
def upgrade_subscription(
    request: UpgradeSubscriptionRequest,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Upgrade/downgrade subscription

    **Authentication Required**: Yes (Bearer token)

    Parameters:
    - new_plan_id: ID of the new plan to switch to
    - effective_date: When to make the change (immediate or end of period)

    Returns:
    - Success status
    - Subscription ID
    - Old and new plan names
    - Next billing date
    """
    try:
        subscription_manager = SubscriptionManager(db)
        result = subscription_manager.upgrade_subscription(
            current_user["id"], request.new_plan_id, request.effective_date
        )

        if "error" in result:
            raise HTTPException(status_code=400, detail=result["error"])

        return result

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/billing/subscriptions/cancel")
def cancel_subscription(
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Cancel the current active subscription locally and in Lago.

    **Authentication Required**: Yes (Bearer token)

    Returns:
    - Success status
    - Cancellation timestamp
    - Any Lago cancellation errors
    """
    try:
        subscription_manager = SubscriptionManager(db)
        result = subscription_manager.cancel_subscription(
            current_user["id"], immediate=True, reason="Auto cancel"
        )

        if "error" in result:
            raise HTTPException(status_code=400, detail=result["error"])

        # Fetch lago_customer_id from DB
        user = db.query(User).filter(User.id == current_user["id"]).first()
        if not user or not getattr(user, "lago_customer_id", None):
            result["message"] = (
                "Subscription canceled locally. No Lago customer ID found."
            )
            return result

        lago_customer_id = user.lago_customer_id

        # Fetch active subscriptions from Lago
        lago_resp = requests.get(
            f"{LAGO_BASE_URL}?external_customer_id={lago_customer_id}",
            headers={"Authorization": f"Bearer {LAGO_API_KEY}"},
        )

        if lago_resp.status_code != 200:
            result["lago_fetch_error"] = lago_resp.text
            return result

        lago_data = lago_resp.json()
        active_subs = [
            sub
            for sub in lago_data.get("subscriptions", [])
            if sub.get("status") == "active"
        ]

        if active_subs:
            external_id = active_subs[0]["external_id"]
            delete_resp = requests.delete(
                f"{LAGO_BASE_URL}/{external_id}",
                headers={
                    "Authorization": f"Bearer {LAGO_API_KEY}",
                    "Content-Type": "application/json",
                },
            )
            if delete_resp.status_code not in (200, 204):
                result["lago_error"] = delete_resp.text
        else:
            result["message"] = (
                "Subscription canceled locally. No active subscription found in Lago."
            )

        return result

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
