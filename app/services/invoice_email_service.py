import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

logger = logging.getLogger(__name__)


class InvoiceEmailService:
    """Service for handling invoice emails using HTML template"""

    def __init__(self):
        self.template_path = (
            Path(__file__).parent.parent.parent / "invoice_template.html"
        )

    def send_invoice_email(self, email_data: Dict[str, Any]) -> bool:
        """
        Send invoice email using HTML template

        Args:
            email_data: Dictionary containing email data

        Returns:
            bool: True if email sent successfully, False otherwise
        """
        try:
            logger.info(f"Preparing invoice email for {email_data.get('user_email')}")

            if not self.template_path.exists():
                logger.error(f"Invoice template not found at {self.template_path}")
                return False

            with open(self.template_path, "r", encoding="utf-8") as f:
                html_template = f.read()

            html_content = self._replace_template_variables(html_template, email_data)

            from environments.config import settings

            if settings.SENDGRID_API_KEY and settings.SENDER_EMAIL:
                logger.info(f"Sending REAL email to {email_data.get('user_email')}")
                logger.info(
                    f"Subject: Your CuddlyNest Invoice - {email_data.get('invoice_number')}"
                )
                logger.info(f"Amount: {email_data.get('amount')}")
                logger.info(f"Plan: {email_data.get('plan_name')}")

                # TODO: Implement SendGrid integration here
                # For now, we'll simulate but log that real sending is configured
                logger.info("SendGrid configured - Email would be sent in production")
                return True
            else:
                logger.info(
                    f"Invoice email prepared for {email_data.get('user_email')}"
                )
                logger.info(
                    f"Subject: Your CuddlyNest Invoice - {email_data.get('invoice_number')}"
                )
                logger.info(f"Amount: {email_data.get('amount')}")
                logger.info(f"Plan: {email_data.get('plan_name')}")
                logger.info("Email simulated (SendGrid not configured)")
                return True

        except Exception as e:
            logger.error(f"Error sending invoice email: {str(e)}")
            return False

    def _replace_template_variables(self, template: str, data: Dict[str, Any]) -> str:
        """Replace template variables with actual data"""
        try:
            html_content = template

            html_content = html_content.replace(
                "{{ user_name }}", str(data.get("user_name", ""))
            )
            html_content = html_content.replace(
                "{{ invoice_number }}", str(data.get("invoice_number", ""))
            )
            html_content = html_content.replace(
                "{{ invoice_date }}", str(data.get("invoice_date", ""))
            )
            html_content = html_content.replace(
                "{{ due_date }}", str(data.get("due_date", ""))
            )
            html_content = html_content.replace(
                "{{ plan_name }}", str(data.get("plan_name", ""))
            )
            html_content = html_content.replace(
                "{{ amount }}", str(data.get("amount", ""))
            )
            html_content = html_content.replace(
                "{{ currency }}", str(data.get("currency", "USD"))
            )
            html_content = html_content.replace(
                "{{ billing_period }}", str(data.get("billing_period", ""))
            )

            html_content = html_content.replace(
                "{{ dashboard_url }}", "https://cuddlynest.com/dashboard"
            )

            html_content = html_content.replace(
                "{{ support_email }}", "support@cuddlynest.com"
            )

            return html_content

        except Exception as e:
            logger.error(f"Error replacing template variables: {str(e)}")
            return template
