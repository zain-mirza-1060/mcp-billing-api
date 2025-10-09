import logging
import uuid
import requests
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.services.subscription_service import SubscriptionManager
from app.database.connection import get_db
from app.models.plan import Plan
from app.models.subscription import Subscription
from app.models.token_balance import TokenBalance
from app.models.user import User
from app.schemas.user import (
    RefreshTokenRequest,
    TokenResponse,
    UserCreate,
    UserResponse,
)
from app.services.user_verification_email_service import UserVerificationEmailService
from app.utils.auth import (
    create_access_token,
    create_refresh_token,
    get_password_hash,
    verify_password,
    verify_refresh_token,
)
from environments.config import settings

logger = logging.getLogger(__name__)

router = APIRouter()

LAGO_API_URL = settings.LAGO_API_URL
LAGO_API_KEY = settings.LAGO_API_KEY


def create_lago_customer(email: str, name: str = None):
    external_id = (
        f"user_{uuid.uuid4().hex[:8]}_{email.replace('@', '_').replace('.', '_')}"
    )

    if not name:
        email_prefix = email.split("@")[0]
        name = email_prefix.replace("_", " ").replace(".", " ").title()

    payload = {
        "customer": {
            "external_id": external_id,
            "email": email,
            "name": name,
            "currency": "USD",
            "billing_configuration": {"invoice_grace_period": 0},
        }
    }

    headers = {
        "Authorization": f"Bearer {LAGO_API_KEY}",
        "Content-Type": "application/json",
    }

    try:
        response = requests.post(
            f"{LAGO_API_URL}/customers", json=payload, headers=headers, timeout=5
        )
        response.raise_for_status()
        data = response.json()
        customer_data = data.get("customer") or data
        lago_customer_id = customer_data.get("external_id")

        if not lago_customer_id:
            logger.warning("Invalid Lago API response - using fallback")
            return external_id

        return lago_customer_id

    except requests.exceptions.RequestException as e:
        logger.warning(f"Failed to create customer in Lago: {e} - using fallback")
        return external_id


@router.post("/signup", response_model=UserResponse, include_in_schema=True)
async def signup(user_data: UserCreate, db: Session = Depends(get_db)):
    existing_user = db.query(User).filter(User.email == user_data.email).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")

    lago_customer_id = create_lago_customer(user_data.email)

    new_user = User(
        email=user_data.email,
        password=get_password_hash(user_data.password),
        lago_customer_id=lago_customer_id,
    )
    db.add(new_user)
    db.flush()

    free_plan = db.query(Plan).filter(Plan.code == "free_plan").first()
    if not free_plan:
        raise HTTPException(status_code=404, detail="Free plan not found")

    subscription_manager = SubscriptionManager(db)
    subscription_result = subscription_manager.start_subscription(
        new_user.id, free_plan.id, start_immediately=True
    )

    if "error" in subscription_result:
        db.rollback()
        logger.error(f"Failed to create subscription: {subscription_result['error']}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to create subscription: {subscription_result['error']}",
        )

    db.refresh(new_user)

    try:
        email_service = UserVerificationEmailService()
        user_name = user_data.email.split("@")[0]
        email_result = await email_service.send_verification_email(
            user_id=new_user.id, user_email=new_user.email, user_name=user_name
        )
        if not email_result.get("success"):
            logger.warning(
                f"Failed to send verification email: {email_result.get('error')}"
            )
    except Exception as e:
        logger.warning(f"Exception sending verification email: {str(e)}")

    return UserResponse(
        id=new_user.id,
        email=new_user.email,
        lago_customer_id=new_user.lago_customer_id,
        assigned_plan=free_plan.name,
    )


@router.post("/signin", response_model=TokenResponse)
def signin(user_data: UserCreate, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == user_data.email).first()
    if not user or not verify_password(user_data.password, user.password):
        raise HTTPException(status_code=400, detail="Invalid email or password")

    access_token = create_access_token(data={"sub": str(user.id)})
    refresh_token = create_refresh_token(data={"sub": str(user.id)})

    user.refresh_token = refresh_token
    db.commit()

    subscription = (
        db.query(Subscription)
        .join(Plan)
        .filter(Subscription.user_id == user.id)
        .first()
    )
    plan_name = subscription.plan.name if subscription else None

    return TokenResponse(
        id=user.id,
        email=user.email,
        lago_customer_id=user.lago_customer_id,
        assigned_plan=plan_name,
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(request: RefreshTokenRequest, db: Session = Depends(get_db)):
    """Refresh access token using refresh token"""

    payload = verify_refresh_token(request.refresh_token)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    # Get user and verify refresh token matches database
    user = db.query(User).filter(User.id == int(user_id)).first()
    if not user or user.refresh_token != request.refresh_token:
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    new_access_token = create_access_token(data={"sub": str(user.id)})
    new_refresh_token = create_refresh_token(data={"sub": str(user.id)})

    # Update refresh token in database
    user.refresh_token = new_refresh_token
    db.commit()

    subscription = (
        db.query(Subscription)
        .join(Plan)
        .filter(Subscription.user_id == user.id)
        .first()
    )
    plan_name = subscription.plan.name if subscription else None

    return TokenResponse(
        id=user.id,
        email=user.email,
        lago_customer_id=user.lago_customer_id,
        assigned_plan=plan_name,
        access_token=new_access_token,
        refresh_token=new_refresh_token,
        token_type="bearer",
    )


@router.post("/resend-verification/{user_id}")
async def resend_verification_email(user_id: int, db: Session = Depends(get_db)):
    """Resend verification email for a user"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if user.status.value == "verified":
        raise HTTPException(status_code=400, detail="User is already verified")

    try:
        email_service = UserVerificationEmailService()
        user_name = user.email.split("@")[0]  # Use email prefix as name
        email_result = await email_service.send_verification_email(
            user_id=user.id, user_email=user.email, user_name=user_name
        )

        if email_result.get("success"):
            return {
                "success": True,
                "message": "Verification email sent successfully",
                "user_email": user.email,
            }
        else:
            raise HTTPException(
                status_code=500,
                detail=f"Failed to send verification email: {email_result.get('error')}",
            )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Error sending verification email: {str(e)}"
        )


@router.get("/all")
def get_all_users(db: Session = Depends(get_db)):
    """Get all users (for debugging/inspection)"""
    users = db.query(User).all()
    return [
        {
            "id": user.id,
            "email": user.email,
            "lago_customer_id": user.lago_customer_id,
            "status": user.status.value if user.status else None,
            "created_at": user.created_at.isoformat() if user.created_at else None,
            "updated_at": user.updated_at.isoformat() if user.updated_at else None,
            "has_refresh_token": bool(user.refresh_token),
        }
        for user in users
    ]
