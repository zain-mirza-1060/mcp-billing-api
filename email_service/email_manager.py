import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, Optional

from app.services.invoice_email_service import InvoiceEmailService
from app.services.user_verification_email_service import UserVerificationEmailService
from email_service.email_config import EmailConfig

logger = logging.getLogger(__name__)


class EmailManager:
    """High-level email management interface following repository patterns"""

    def __init__(self):
        self.verification_service = UserVerificationEmailService()
        self.invoice_service = InvoiceEmailService()
        self.email_config = EmailConfig()
        self._executor = ThreadPoolExecutor(max_workers=5)

    # User Verification Methods
    def send_verification_email(
        self,
        user_email: str,
        user_name: str,
        verification_token: str,
        verification_url: Optional[str] = None,
    ) -> None:
        """Send user verification email in background"""
        self._send_in_background(
            self._send_verification_email_async,
            user_email,
            user_name,
            verification_token,
            verification_url,
        )

    def send_welcome_email(self, user_email: str, user_name: str) -> None:
        """Send welcome email in background"""
        self._send_in_background(self._send_welcome_email_async, user_email, user_name)

    # Invoice Methods
    def send_invoice_email(
        self,
        user_email: str,
        user_name: str,
        invoice_data: Dict[str, Any],
        invoice_pdf_url: Optional[str] = None,
        invoice_html: Optional[str] = None,
    ) -> None:
        """Send invoice email in background"""
        self._send_in_background(
            self._send_invoice_email_async,
            user_email,
            user_name,
            invoice_data,
            invoice_pdf_url,
            invoice_html,
        )

    def send_payment_confirmation_email(
        self, user_email: str, user_name: str, payment_data: Dict[str, Any]
    ) -> None:
        """Send payment confirmation email in background"""
        self._send_in_background(
            self._send_payment_confirmation_email_async,
            user_email,
            user_name,
            payment_data,
        )

    def send_subscription_renewal_reminder(
        self, user_email: str, user_name: str, subscription_data: Dict[str, Any]
    ) -> None:
        """Send subscription renewal reminder in background"""
        self._send_in_background(
            self._send_subscription_renewal_reminder_async,
            user_email,
            user_name,
            subscription_data,
        )

    # Async wrapper methods for background execution
    async def _send_verification_email_async(
        self,
        user_email: str,
        user_name: str,
        verification_token: str,
        verification_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Async wrapper for verification email"""
        return await self.verification_service.send_verification_email(
            user_email, user_name, verification_token, verification_url
        )

    async def _send_welcome_email_async(
        self, user_email: str, user_name: str
    ) -> Dict[str, Any]:
        """Async wrapper for welcome email"""
        return await self.verification_service.send_welcome_email(user_email, user_name)

    async def _send_invoice_email_async(
        self,
        user_email: str,
        user_name: str,
        invoice_data: Dict[str, Any],
        invoice_pdf_url: Optional[str] = None,
        invoice_html: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Async wrapper for invoice email"""
        return await self.invoice_service.send_invoice_email(
            user_email, user_name, invoice_data, invoice_pdf_url, invoice_html
        )

    async def _send_payment_confirmation_email_async(
        self, user_email: str, user_name: str, payment_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Async wrapper for payment confirmation email"""
        return await self.invoice_service.send_payment_confirmation_email(
            user_email, user_name, payment_data
        )

    async def _send_subscription_renewal_reminder_async(
        self, user_email: str, user_name: str, subscription_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Async wrapper for subscription renewal reminder"""
        return await self.invoice_service.send_subscription_renewal_reminder(
            user_email, user_name, subscription_data
        )

    # Background execution helper
    def _send_in_background(self, async_func, *args, **kwargs) -> None:
        """Execute email sending in background thread"""
        try:

            def run_async():
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    result = loop.run_until_complete(async_func(*args, **kwargs))
                    if result.get("success"):
                        logger.info(
                            f"Background email sent successfully: {result.get('message', '')}"
                        )
                    else:
                        logger.error(
                            f"Background email failed: {result.get('error', 'Unknown error')}"
                        )
                finally:
                    loop.close()

            self._executor.submit(run_async)
            logger.info(f"Email queued for background execution")

        except Exception as e:
            logger.error(f"Failed to queue email for background execution: {str(e)}")

    # Synchronous methods for immediate execution (useful for testing)
    async def send_verification_email_sync(
        self,
        user_email: str,
        user_name: str,
        verification_token: str,
        verification_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Send verification email synchronously (for testing)"""
        return await self.verification_service.send_verification_email(
            user_email, user_name, verification_token, verification_url
        )

    async def send_invoice_email_sync(
        self,
        user_email: str,
        user_name: str,
        invoice_data: Dict[str, Any],
        invoice_pdf_url: Optional[str] = None,
        invoice_html: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Send invoice email synchronously (for testing)"""
        return await self.invoice_service.send_invoice_email(
            user_email, user_name, invoice_data, invoice_pdf_url, invoice_html
        )

    # Configuration and status methods
    def get_config_status(self) -> Dict[str, Any]:
        """Get email configuration status"""
        return self.email_config.get_config_summary()

    def is_configured(self) -> bool:
        """Check if email system is properly configured"""
        return self.email_config.is_configured()

    def get_service_status(self) -> Dict[str, Any]:
        """Get status of all email services"""
        return {
            "email_manager": "initialized",
            "verification_service": "initialized",
            "invoice_service": "initialized",
            "configuration": self.get_config_status(),
            "is_configured": self.is_configured(),
        }

    def __del__(self):
        """Cleanup executor on destruction"""
        if hasattr(self, "_executor"):
            self._executor.shutdown(wait=False)
