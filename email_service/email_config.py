import logging
import os
from typing import Any, Dict

from environments.config import settings

logger = logging.getLogger(__name__)


class EmailConfig:
    """Email configuration management following repository patterns"""

    SENDGRID_API_KEY = settings.SENDGRID_API_KEY
    SENDER_EMAIL = settings.SENDER_EMAIL
    SENDER_NAME = settings.SENDER_NAME
    MONITORING_EMAIL = settings.MONITORING_EMAIL

    TEMPLATE_IDS = {
        "user_verification": os.getenv("TEMPLATE_ID_USER_VERIFICATION", ""),
        "invoice": os.getenv("TEMPLATE_ID_INVOICE", ""),
    }

    EMAIL_SUBJECTS = {
        "user_verification": "Verify Your CuddlyNest Account",
        "invoice": "Your CuddlyNest Invoice",
    }

    @classmethod
    def get_template_id(cls, action: str) -> str:
        """Get template ID for email action"""
        template_id = cls.TEMPLATE_IDS.get(action, "")
        if not template_id:
            logger.warning(f"No template ID configured for action: {action}")
        return template_id

    @classmethod
    def get_email_subject(cls, action: str) -> str:
        """Get email subject for action"""
        return cls.EMAIL_SUBJECTS.get(action, "CuddlyNest Notification")

    @classmethod
    def is_configured(cls) -> bool:
        """Check if email configuration is properly set up"""
        if not cls.SENDGRID_API_KEY:
            logger.warning("SENDGRID_API_KEY not configured")
            return False

        if not cls.SENDER_EMAIL:
            logger.warning("SENDER_EMAIL not configured")
            return False

        return True

    @classmethod
    def get_config_summary(cls) -> Dict[str, Any]:
        """Get configuration summary for debugging"""
        return {
            "sendgrid_configured": bool(cls.SENDGRID_API_KEY),
            "sender_email": cls.SENDER_EMAIL,
            "sender_name": cls.SENDER_NAME,
            "monitoring_email": cls.MONITORING_EMAIL,
            "template_ids": {
                action: bool(template_id)
                for action, template_id in cls.TEMPLATE_IDS.items()
            },
        }
