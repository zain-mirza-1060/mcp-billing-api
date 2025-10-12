import asyncio
import logging
from typing import Any, Dict, Optional

from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import (
    Attachment,
    Disposition,
    FileContent,
    FileName,
    FileType,
    Mail,
)

from .email_config import EmailConfig

logger = logging.getLogger(__name__)


class EmailClient:
    """SendGrid email client wrapper following repository patterns"""

    def __init__(
        self,
        template_id: str,
        recipient_email: str,
        recipient_name: str,
        template_data: Dict[str, Any],
    ):
        self.template_id = template_id
        self.recipient_email = recipient_email
        self.recipient_name = recipient_name
        self.template_data = template_data

        self.sendgrid_api_key = EmailConfig.SENDGRID_API_KEY
        self.sender_email = EmailConfig.SENDER_EMAIL
        self.sender_name = EmailConfig.SENDER_NAME
        self.monitoring_email = EmailConfig.MONITORING_EMAIL

        if not self.sendgrid_api_key:
            logger.error("SENDGRID_API_KEY not configured")
            raise ValueError("SendGrid API key not configured")

        if not self.sender_email:
            logger.error("SENDER_EMAIL not configured")
            raise ValueError("Sender email not configured")

    async def send_email(
        self, subject: str, attachments: Optional[list] = None
    ) -> Dict[str, Any]:
        """
        Send email using SendGrid

        Args:
            subject: Email subject
            attachments: Optional list of attachments

        Returns:
            Dict with success status and response details
        """
        try:
            logger.info(
                f"Sending email to {self.recipient_email} with subject: {subject}"
            )

            sg = SendGridAPIClient(self.sendgrid_api_key)

            # Build message
            message = Mail(
                from_email=(self.sender_email, self.sender_name),
                to_emails=(self.recipient_email, self.recipient_name),
                subject=subject,
            )

            # Use dynamic template
            message.template_id = self.template_id
            message.dynamic_template_data = self.template_data

            # Add attachments if provided
            if attachments:
                for attachment in attachments:
                    message.add_attachment(attachment)

            response = await asyncio.to_thread(sg.send, message)

            logger.info(f"Email sent successfully (status: {response.status_code})")

            if self.monitoring_email:
                await self._send_monitoring_copy(sg, subject, attachments)

            return {
                "success": True,
                "status_code": response.status_code,
                "message": "Email sent successfully",
            }

        except Exception as e:
            logger.error(f"Error sending email: {str(e)}")
            return {
                "success": False,
                "error": str(e),
                "message": "Failed to send email",
            }

    async def _send_monitoring_copy(
        self, sg: SendGridAPIClient, subject: str, attachments: Optional[list] = None
    ) -> None:
        """Send copy to monitoring email"""
        try:
            logger.info(f"Sending monitoring copy to {self.monitoring_email}")

            copy_message = Mail(
                from_email=(self.sender_email, self.sender_name),
                to_emails=self.monitoring_email,
                subject=f"[MONITORING COPY] {subject}",
            )
            copy_message.template_id = self.template_id
            copy_message.dynamic_template_data = self.template_data

            # Add attachments if provided
            if attachments:
                for attachment in attachments:
                    copy_message.add_attachment(attachment)

            await asyncio.to_thread(sg.send, copy_message)
            logger.info("Monitoring copy sent successfully")

        except Exception as e:
            logger.error(f"Failed to send monitoring copy: {str(e)}")
            # Don't raise error for monitoring copy failures

    async def attach_pdf_from_url(self, url: str, filename: str) -> Attachment:
        """
        Generate PDF from URL and create attachment

        Args:
            url: URL to generate PDF from
            filename: Name for the PDF file

        Returns:
            SendGrid Attachment object
        """
        try:
            import base64

            from playwright.async_api import async_playwright

            logger.info(f"Generating PDF from URL: {url}")

            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                page = await browser.new_page()
                await page.goto(url, wait_until="domcontentloaded")
                pdf_bytes = await page.pdf(format="A4", print_background=True)
                await browser.close()

                return Attachment(
                    FileContent(base64.b64encode(pdf_bytes).decode("utf-8")),
                    FileName(filename),
                    FileType("application/pdf"),
                    Disposition("attachment"),
                )

        except Exception as e:
            logger.error(f"Failed to generate PDF from URL {url}: {str(e)}")
            raise

    async def attach_pdf_from_html(
        self, html_content: str, filename: str
    ) -> Attachment:
        """
        Generate PDF from HTML content and create attachment

        Args:
            html_content: HTML content to convert to PDF
            filename: Name for the PDF file

        Returns:
            SendGrid Attachment object
        """
        try:
            import base64

            from playwright.async_api import async_playwright

            logger.info(f"Generating PDF from HTML content")

            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                page = await browser.new_page()
                await page.set_content(html_content)
                pdf_bytes = await page.pdf(format="A4", print_background=True)
                await browser.close()

                return Attachment(
                    FileContent(base64.b64encode(pdf_bytes).decode("utf-8")),
                    FileName(filename),
                    FileType("application/pdf"),
                    Disposition("attachment"),
                )

        except Exception as e:
            logger.error(f"Failed to generate PDF from HTML: {str(e)}")
            raise
