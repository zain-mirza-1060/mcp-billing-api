from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel

from app.models.invoice import InvoiceStatus


class GenerateInvoicesRequest(BaseModel):
    period: str = "monthly"
    force_regenerate: Optional[bool] = False


class GenerateInvoicesResponse(BaseModel):
    success: bool
    invoices_generated: int
    emails_sent: int
    total_subscriptions: int
    invoice_numbers: List[str]
    errors: List[str]
    billing_period: dict


class InvoiceResponse(BaseModel):
    id: int
    invoice_number: str
    user_id: int
    subscription_id: int
    invoice_date: datetime
    due_date: datetime
    status: InvoiceStatus
    total_amount_cents: int
    currency: str
    billing_period_start: datetime
    billing_period_end: datetime
    sent_at: Optional[datetime]
    viewed_at: Optional[datetime]
    paid_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


class InvoiceListResponse(BaseModel):
    success: bool
    total_invoices: int
    invoices: List[InvoiceResponse]


class InvoiceStatsResponse(BaseModel):
    success: bool
    stats: dict
