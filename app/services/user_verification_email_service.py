import logging
from enum import Enum
from typing import Any, Dict, Optional

from app.services.user_verification_service import UserVerificationService
from email_service.email_client import EmailClient
from email_service.email_config import EmailConfig
from environments.config import settings

logger = logging.getLogger(__name__)


class EmailAction(str, Enum):
    """Email action types"""

    USER_VERIFICATION = "user_verification"
    INVOICE = "invoice"


class UserVerificationEmailService:
    """Service for handling user verification emails"""

    def __init__(self):
        self.email_config = EmailConfig()
        self.verification_service = UserVerificationService()

    async def send_verification_email(
        self, user_id: int, user_email: str, user_name: str, base_url: str = None
    ) -> Dict[str, Any]:
        """
        Send user verification email

        Args:
            user_id: User's database ID
            user_email: User's email address
            user_name: User's display name
            base_url: Base URL for verification link

        Returns:
            Dict with success status and details
        """
        try:
            logger.info(f"Starting user verification email for {user_email}")

            # Validate configuration
            if not self.email_config.is_configured():
                return {
                    "success": False,
                    "error": "Email configuration not properly set up",
                }

            template_id = self.email_config.get_template_id(
                EmailAction.USER_VERIFICATION.value
            )
            if not template_id:
                return {
                    "success": False,
                    "error": "User verification template ID not configured",
                }

            subject = self.email_config.get_email_subject(
                EmailAction.USER_VERIFICATION.value
            )

            # Generate verification URL using the verification service
            verification_url = self.verification_service.generate_verification_url(
                user_id, user_email, base_url or settings.VERIFICATION_BASE_URL
            )
            verification_token = (
                verification_url.split("token=")[-1]
                if "token=" in verification_url
                else ""
            )

            template_data = {
                "user_name": user_name,
                "user_email": user_email,
                "verification_token": verification_token,
                "verification_url": verification_url,
                "company_name": "CuddlyNest",
                "support_email": "support@cuddlynest.com",
            }

            email_client = EmailClient(
                template_id=template_id,
                recipient_email=user_email,
                recipient_name=user_name,
                template_data=template_data,
            )

            result = await email_client.send_email(subject)

            if result["success"]:
                logger.info(
                    f"User verification email sent successfully to {user_email}"
                )
                return {
                    "success": True,
                    "message": "Verification email sent successfully",
                    "user_email": user_email,
                    "verification_url": verification_url,
                }
            else:
                logger.error(
                    f"Failed to send verification email to {user_email}: {result.get('error')}"
                )
                return {
                    "success": False,
                    "error": result.get("error", "Unknown error"),
                    "user_email": user_email,
                }

        except Exception as e:
            logger.error(f"Error sending verification email to {user_email}: {str(e)}")
            return {"success": False, "error": str(e), "user_email": user_email}

    async def send_welcome_email(
        self, user_email: str, user_name: str
    ) -> Dict[str, Any]:
        """
        Send welcome email after successful verification

        Args:
            user_email: User's email address
            user_name: User's display name

        Returns:
            Dict with success status and details
        """
        try:
            logger.info(f"Starting welcome email for {user_email}")

            # For now, we'll use the same template as verification but with different data
            template_id = self.email_config.get_template_id(
                EmailAction.USER_VERIFICATION.value
            )
            if not template_id:
                return {"success": False, "error": "Email template not configured"}

            subject = "Welcome to CuddlyNest!"

            template_data = {
                "user_name": user_name,
                "user_email": user_email,
                "company_name": "CuddlyNest",
                "dashboard_url": "https://cuddlynest.com/",
                "support_email": "support@cuddlynest.com",
                "is_welcome": True,
            }

            email_client = EmailClient(
                template_id=template_id,
                recipient_email=user_email,
                recipient_name=user_name,
                template_data=template_data,
            )

            result = await email_client.send_email(subject)

            if result["success"]:
                logger.info(f"Welcome email sent successfully to {user_email}")
                return {
                    "success": True,
                    "message": "Welcome email sent successfully",
                    "user_email": user_email,
                }
            else:
                logger.error(
                    f"Failed to send welcome email to {user_email}: {result.get('error')}"
                )
                return {
                    "success": False,
                    "error": result.get("error", "Unknown error"),
                    "user_email": user_email,
                }

        except Exception as e:
            logger.error(f"Error sending welcome email to {user_email}: {str(e)}")
            return {"success": False, "error": str(e), "user_email": user_email}

    def get_config_status(self) -> Dict[str, Any]:
        """Get configuration status for debugging"""
        return self.email_config.get_config_summary()
