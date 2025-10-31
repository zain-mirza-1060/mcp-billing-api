import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from sqlalchemy import and_
from sqlalchemy.orm import Session

from app.models.invoice import Invoice, InvoiceStatus
from app.models.plan import Plan
from app.models.subscription import Subscription, SubscriptionStatus
from app.models.user import User
from app.services.invoice_email_service import InvoiceEmailService

logger = logging.getLogger(__name__)


class InvoiceService:
    """Service for managing invoice generation and email delivery"""

    def __init__(self, db: Session):
        self.db = db
        self.email_service = InvoiceEmailService()

    def generate_monthly_invoices(self, force_regenerate: bool = False) -> Dict:
        """
        Generate monthly invoices for all active subscriptions

        Args:
            force_regenerate: If True, regenerate invoices even if they exist

        Returns:
            Dict with generation results
        """
        try:
            logger.info("Starting monthly invoice generation")

            end_date = datetime.utcnow()
            start_date = end_date - timedelta(days=30)

            logger.info(f"Billing period: {start_date.date()} to {end_date.date()}")

            active_subscriptions = (
                self.db.query(Subscription)
                .filter(Subscription.status == SubscriptionStatus.ACTIVE)
                .all()
            )

            logger.info(f"Found {len(active_subscriptions)} active subscriptions")

            generated_invoices = []
            errors = []

            for subscription in active_subscriptions:
                try:
                    if not force_regenerate:
                        existing_invoice = (
                            self.db.query(Invoice)
                            .filter(
                                and_(
                                    Invoice.user_id == subscription.user_id,
                                    Invoice.subscription_id == subscription.id,
                                    Invoice.billing_period_start == start_date,
                                    Invoice.billing_period_end == end_date,
                                )
                            )
                            .first()
                        )

                        if existing_invoice:
                            logger.info(
                                f"Invoice already exists for user {subscription.user_id}, skipping"
                            )
                            continue

                    invoice = self._create_invoice(subscription, start_date, end_date)
                    if invoice:
                        generated_invoices.append(invoice)
                        logger.info(
                            f"Generated invoice {invoice.invoice_number} for user {subscription.user_id}"
                        )

                except Exception as e:
                    error_msg = f"Error generating invoice for user {subscription.user_id}: {str(e)}"
                    logger.error(error_msg)
                    errors.append(error_msg)

            sent_count = 0
            for invoice in generated_invoices:
                try:
                    if self._send_invoice_email(invoice):
                        sent_count += 1
                        logger.info(f"Email sent for invoice {invoice.invoice_number}")
                except Exception as e:
                    error_msg = f"Error sending email for invoice {invoice.invoice_number}: {str(e)}"
                    logger.error(error_msg)
                    errors.append(error_msg)

            result = {
                "success": True,
                "invoices_generated": len(generated_invoices),
                "emails_sent": sent_count,
                "total_subscriptions": len(active_subscriptions),
                "invoice_numbers": [inv.invoice_number for inv in generated_invoices],
                "errors": errors,
                "billing_period": {
                    "start": start_date.isoformat(),
                    "end": end_date.isoformat(),
                },
            }

            logger.info(f"Invoice generation completed: {result}")
            return result

        except Exception as e:
            logger.error(f"Error in generate_monthly_invoices: {str(e)}")
            return {
                "success": False,
                "error": str(e),
                "invoices_generated": 0,
                "emails_sent": 0,
            }

    def _create_invoice(
        self, subscription: Subscription, start_date: datetime, end_date: datetime
    ) -> Optional[Invoice]:
        """Create invoice record for a subscription"""
        try:
            user = self.db.query(User).filter(User.id == subscription.user_id).first()
            plan = self.db.query(Plan).filter(Plan.id == subscription.plan_id).first()

            if not user or not plan:
                logger.error(
                    f"User or plan not found for subscription {subscription.id}"
                )
                return None

            invoice_number = self._generate_invoice_number()

            due_date = datetime.utcnow() + timedelta(days=30)

            invoice = Invoice(
                user_id=subscription.user_id,
                subscription_id=subscription.id,
                invoice_number=invoice_number,
                invoice_date=datetime.utcnow(),
                due_date=due_date,
                status=InvoiceStatus.PENDING,
                total_amount_cents=plan.amount_cents,
                currency=plan.amount_currency,
                billing_period_start=start_date,
                billing_period_end=end_date,
            )

            self.db.add(invoice)
            self.db.commit()
            self.db.refresh(invoice)

            return invoice

        except Exception as e:
            logger.error(f"Error creating invoice: {str(e)}")
            self.db.rollback()
            return None

    def _generate_invoice_number(self) -> str:
        """Generate unique invoice number"""
        # Format: INV-YYYY-MM-XXXX
        current_date = datetime.utcnow()
        year_month = current_date.strftime("%Y-%m")

        month_start = current_date.replace(
            day=1, hour=0, minute=0, second=0, microsecond=0
        )
        count = self.db.query(Invoice).filter(Invoice.created_at >= month_start).count()

        invoice_number = f"INV-{year_month}-{count + 1:04d}"

        while (
            self.db.query(Invoice)
            .filter(Invoice.invoice_number == invoice_number)
            .first()
        ):
            count += 1
            invoice_number = f"INV-{year_month}-{count + 1:04d}"

        return invoice_number

    def _send_invoice_email(self, invoice: Invoice) -> bool:
        """Send invoice email to user"""
        try:
            user = self.db.query(User).filter(User.id == invoice.user_id).first()
            plan = (
                self.db.query(Plan)
                .join(Subscription)
                .filter(Subscription.id == invoice.subscription_id)
                .first()
            )

            if not user or not plan:
                logger.error(f"User or plan not found for invoice {invoice.id}")
                return False

            email_data = {
                "user_name": user.email.split("@")[0],  # Use email prefix as name
                "user_email": user.email,
                "invoice_number": invoice.invoice_number,
                "invoice_date": invoice.invoice_date.strftime("%B %d, %Y"),
                "due_date": invoice.due_date.strftime("%B %d, %Y"),
                "plan_name": plan.name,
                "amount": f"${invoice.total_amount_cents / 100:.2f}",
                "currency": invoice.currency,
                "billing_period": f"{invoice.billing_period_start.strftime('%b %d')} - {invoice.billing_period_end.strftime('%b %d, %Y')}",
            }

            success = self.email_service.send_invoice_email(email_data)

            if success:
                invoice.status = InvoiceStatus.SENT
                invoice.sent_at = datetime.utcnow()
                self.db.commit()
                logger.info(
                    f"Invoice email sent successfully for {invoice.invoice_number}"
                )
            else:
                logger.error(
                    f"Failed to send invoice email for {invoice.invoice_number}"
                )

            return success

        except Exception as e:
            logger.error(f"Error sending invoice email: {str(e)}")
            return False

    def get_invoice_by_id(self, invoice_id: int) -> Optional[Invoice]:
        """Get invoice by ID"""
        return self.db.query(Invoice).filter(Invoice.id == invoice_id).first()

    def get_user_invoices(self, user_id: int) -> List[Invoice]:
        """Get all invoices for a user"""
        return (
            self.db.query(Invoice)
            .filter(Invoice.user_id == user_id)
            .order_by(Invoice.created_at.desc())
            .all()
        )

    def update_invoice_status(self, invoice_id: int, status: InvoiceStatus) -> bool:
        """Update invoice status"""
        try:
            invoice = self.db.query(Invoice).filter(Invoice.id == invoice_id).first()
            if not invoice:
                return False

            invoice.status = status

            if status == InvoiceStatus.VIEWED:
                invoice.viewed_at = datetime.utcnow()
            elif status == InvoiceStatus.PAID:
                invoice.paid_at = datetime.utcnow()

            self.db.commit()
            return True

        except Exception as e:
            logger.error(f"Error updating invoice status: {str(e)}")
            self.db.rollback()
            return False
