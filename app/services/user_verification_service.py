import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import jwt
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.user import User, UserStatus
from environments.config import settings

logger = logging.getLogger(__name__)


class UserVerificationService:
    """Service for handling user email verification tokens"""

    def __init__(self):
        self.secret_key = settings.SECRET_KEY
        self.algorithm = "HS256"
        self.expiration_hours = 24

    def generate_verification_token(self, user_id: int, user_email: str) -> str:
        """
        Generate a JWT token for email verification

        Args:
            user_id: User's database ID
            user_email: User's email address

        Returns:
            JWT token string
        """
        try:
            payload = {
                "user_id": user_id,
                "user_email": user_email,
                "type": "email_verification",
                "exp": datetime.now(timezone.utc)
                + timedelta(hours=self.expiration_hours),
                "iat": datetime.now(timezone.utc),
            }

            token = jwt.encode(payload, self.secret_key, algorithm=self.algorithm)
            logger.info(f"Generated verification token for user {user_id}")
            return token

        except Exception as e:
            logger.error(
                f"Error generating verification token for user {user_id}: {str(e)}"
            )
            raise HTTPException(
                status_code=500, detail="Failed to generate verification token"
            )

    def generate_verification_url(
        self, user_id: int, user_email: str, base_url: str = "https://cuddlynest.com"
    ) -> str:
        """
        Generate a complete verification URL

        Args:
            user_id: User's database ID
            user_email: User's email address
            base_url: Base URL for the verification endpoint

        Returns:
            Complete verification URL
        """
        token = self.generate_verification_token(user_id, user_email)
        return f"{base_url}/verify?token={token}"

    def verify_token(self, token: str) -> Dict[str, Any]:
        """
        Verify and decode a verification token

        Args:
            token: JWT token to verify

        Returns:
            Decoded token payload

        Raises:
            HTTPException: If token is invalid or expired
        """
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=[self.algorithm])

            # Validate token type
            if payload.get("type") != "email_verification":
                raise HTTPException(status_code=400, detail="Invalid token type")

            # Check if token is expired
            exp_timestamp = payload.get("exp")
            if exp_timestamp and datetime.now(timezone.utc).timestamp() > exp_timestamp:
                raise HTTPException(
                    status_code=400, detail="Verification token has expired"
                )

            logger.info(
                f"Successfully verified token for user {payload.get('user_id')}"
            )
            return payload

        except jwt.ExpiredSignatureError:
            logger.warning("Verification token has expired")
            raise HTTPException(
                status_code=400, detail="Verification token has expired"
            )
        except jwt.InvalidTokenError as e:
            logger.warning(f"Invalid verification token: {str(e)}")
            raise HTTPException(status_code=400, detail="Invalid verification token")
        except Exception as e:
            logger.error(f"Error verifying token: {str(e)}")
            raise HTTPException(status_code=500, detail="Failed to verify token")

    def verify_user_email(self, token: str, db: Session) -> Dict[str, Any]:
        """
        Verify user email using token and update user status

        Args:
            token: Verification token
            db: Database session

        Returns:
            Success response with user details

        Raises:
            HTTPException: If verification fails
        """
        try:
            # Verify token
            payload = self.verify_token(token)
            user_id = payload.get("user_id")
            user_email = payload.get("user_email")

            if not user_id or not user_email:
                raise HTTPException(status_code=400, detail="Invalid token payload")

            # Get user from database
            user = db.query(User).filter(User.id == user_id).first()
            if not user:
                raise HTTPException(status_code=404, detail="User not found")

            # Check if user email matches token
            if user.email != user_email:
                raise HTTPException(status_code=400, detail="Email mismatch")

            # Check if user is already verified
            if user.status == UserStatus.VERIFIED:
                logger.info(f"User {user_id} is already verified")
                return {
                    "success": True,
                    "message": "Email already verified",
                    "user_id": user.id,
                    "email": user.email,
                    "status": user.status.value,
                }

            # Update user status to verified
            user.status = UserStatus.VERIFIED
            user.updated_at = datetime.now(timezone.utc)
            db.commit()
            db.refresh(user)

            logger.info(f"Successfully verified user {user_id}")
            return {
                "success": True,
                "message": "Email verified successfully",
                "user_id": user.id,
                "email": user.email,
                "status": user.status.value,
            }

        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error verifying user email: {str(e)}")
            db.rollback()
            raise HTTPException(status_code=500, detail="Failed to verify email")

    def get_verification_status(self, user_id: int, db: Session) -> Dict[str, Any]:
        """
        Get verification status for a user

        Args:
            user_id: User's database ID
            db: Database session

        Returns:
            User verification status
        """
        try:
            user = db.query(User).filter(User.id == user_id).first()
            if not user:
                raise HTTPException(status_code=404, detail="User not found")

            return {
                "user_id": user.id,
                "email": user.email,
                "status": user.status.value,
                "is_verified": user.status == UserStatus.VERIFIED,
                "created_at": user.created_at.isoformat() if user.created_at else None,
                "updated_at": user.updated_at.isoformat() if user.updated_at else None,
            }

        except HTTPException:
            raise
        except Exception as e:
            logger.error(
                f"Error getting verification status for user {user_id}: {str(e)}"
            )
            raise HTTPException(
                status_code=500, detail="Failed to get verification status"
            )

    def resend_verification_token(
        self, user_id: int, user_email: str, base_url: str = "https://cuddlynest.com"
    ) -> Dict[str, Any]:
        """
        Generate a new verification token for resending

        Args:
            user_id: User's database ID
            user_email: User's email address
            base_url: Base URL for the verification endpoint

        Returns:
            New verification token and URL
        """
        try:
            token = self.generate_verification_token(user_id, user_email)
            verification_url = f"{base_url}/verify?token={token}"

            logger.info(f"Generated new verification token for user {user_id}")
            return {
                "success": True,
                "message": "New verification token generated",
                "token": token,
                "verification_url": verification_url,
                "expires_in_hours": self.expiration_hours,
            }

        except Exception as e:
            logger.error(
                f"Error generating new verification token for user {user_id}: {str(e)}"
            )
            raise HTTPException(
                status_code=500, detail="Failed to generate new verification token"
            )
