from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.user import User
from app.services.user_verification_service import UserVerificationService
from environments.config import settings

router = APIRouter()


@router.post("/verify")
def verify_email(
    token: str = Query(..., description="Verification token"),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Verify user email using verification token
    """
    verification_service = UserVerificationService()
    return verification_service.verify_user_email(token, db)


@router.get("/status/{user_id}")
def get_verification_status(
    user_id: int, db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    Get verification status for a user
    """
    verification_service = UserVerificationService()
    return verification_service.get_verification_status(user_id, db)


@router.post("/resend/{user_id}")
def resend_verification(
    user_id: int,
    base_url: str = Query(default=None, description="Base URL for verification link"),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Resend verification email for a user
    """
    # Get user from database
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    verification_service = UserVerificationService()
    return verification_service.resend_verification_token(
        user.id, user.email, base_url or settings.VERIFICATION_BASE_URL
    )


@router.post("/generate/{user_id}")
def generate_verification_token(
    user_id: int,
    base_url: str = Query(default=None, description="Base URL for verification link"),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """
    Generate verification token for a user (for testing purposes)
    """
    # Get user from database
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    verification_service = UserVerificationService()
    verification_url = verification_service.generate_verification_url(
        user.id, user.email, base_url or settings.VERIFICATION_BASE_URL
    )

    return {
        "success": True,
        "message": "Verification token generated",
        "user_id": user.id,
        "email": user.email,
        "verification_url": verification_url,
        "expires_in_hours": 24,
    }
