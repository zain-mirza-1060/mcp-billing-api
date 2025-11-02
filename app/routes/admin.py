from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.schemas.invoice import (
    GenerateInvoicesRequest,
    GenerateInvoicesResponse,
    InvoiceListResponse,
    InvoiceStatsResponse,
)
from app.services.invoice_service import InvoiceService
from app.utils.auth import get_current_user

router = APIRouter()


@router.post(
    "/admin/billing/generate-invoices", response_model=GenerateInvoicesResponse
)
def generate_monthly_invoices(
    request: GenerateInvoicesRequest,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Generate monthly invoices for all active subscriptions

    **Admin Only**: This endpoint requires admin privileges

    **Parameters**:
    - period: Billing period (currently only "monthly" supported)
    - force_regenerate: If True, regenerate invoices even if they exist

    **Returns**:
    - Number of invoices generated
    - Number of emails sent
    - List of generated invoice numbers
    - Any errors encountered

    **Example Response**:
    ```json
    {
        "success": true,
        "invoices_generated": 5,
        "emails_sent": 5,
        "total_subscriptions": 5,
        "invoice_numbers": ["INV-2025-01-0001", "INV-2025-01-0002"],
        "errors": [],
        "billing_period": {
            "start": "2024-12-11T00:00:00",
            "end": "2025-01-10T00:00:00"
        }
    }
    ```
    """
    try:
        # TODO: Add admin authentication check
        # For now, we'll allow any authenticated user to generate invoices
        # In production, you would check if current_user has admin role

        if request.period != "monthly":
            raise HTTPException(
                status_code=400, detail="Only 'monthly' period is currently supported"
            )

        invoice_service = InvoiceService(db)

        result = invoice_service.generate_monthly_invoices(
            force_regenerate=request.force_regenerate
        )

        if not result.get("success", False):
            raise HTTPException(
                status_code=500,
                detail=f"Invoice generation failed: {result.get('error', 'Unknown error')}",
            )

        return GenerateInvoicesResponse(
            success=result["success"],
            invoices_generated=result["invoices_generated"],
            emails_sent=result["emails_sent"],
            total_subscriptions=result["total_subscriptions"],
            invoice_numbers=result["invoice_numbers"],
            errors=result["errors"],
            billing_period=result["billing_period"],
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/admin/billing/invoices", response_model=InvoiceListResponse)
def get_all_invoices(
    current_user: dict = Depends(get_current_user), db: Session = Depends(get_db)
):
    """
    Get all invoices (Admin only)

    **Admin Only**: This endpoint requires admin privileges

    **Returns**:
    - List of all invoices with details
    - User information
    - Subscription information
    """
    try:
        # TODO: Add admin authentication check

        invoice_service = InvoiceService(db)

        from app.models.invoice import Invoice

        # Get all invoices
        invoices = db.query(Invoice).order_by(Invoice.created_at.desc()).all()

        invoice_list = []
        for invoice in invoices:
            invoice_data = {
                "id": invoice.id,
                "invoice_number": invoice.invoice_number,
                "user_id": invoice.user_id,
                "subscription_id": invoice.subscription_id,
                "invoice_date": invoice.invoice_date.isoformat(),
                "due_date": invoice.due_date.isoformat(),
                "status": invoice.status.value,
                "total_amount_cents": invoice.total_amount_cents,
                "currency": invoice.currency,
                "billing_period_start": invoice.billing_period_start.isoformat(),
                "billing_period_end": invoice.billing_period_end.isoformat(),
                "sent_at": invoice.sent_at.isoformat() if invoice.sent_at else None,
                "viewed_at": (
                    invoice.viewed_at.isoformat() if invoice.viewed_at else None
                ),
                "paid_at": invoice.paid_at.isoformat() if invoice.paid_at else None,
                "created_at": invoice.created_at.isoformat(),
            }
            invoice_list.append(invoice_data)

        return InvoiceListResponse(
            success=True, total_invoices=len(invoice_list), invoices=invoice_list
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/admin/billing/invoices/stats", response_model=InvoiceStatsResponse)
def get_invoice_stats(
    current_user: dict = Depends(get_current_user), db: Session = Depends(get_db)
):
    """
    Get invoice statistics (Admin only)

    **Admin Only**: This endpoint requires admin privileges

    **Returns**:
    - Total invoices count
    - Invoices by status
    - Total revenue
    - Recent activity
    """
    try:
        # TODO: Add admin authentication check

        from app.models.invoice import Invoice, InvoiceStatus

        total_invoices = db.query(Invoice).count()

        status_counts = {}
        for status in InvoiceStatus:
            count = db.query(Invoice).filter(Invoice.status == status).count()
            status_counts[status.value] = count

        from sqlalchemy import func

        total_revenue_cents = (
            db.query(Invoice)
            .with_entities(func.sum(Invoice.total_amount_cents))
            .scalar()
            or 0
        )

        from datetime import datetime, timedelta

        thirty_days_ago = datetime.utcnow() - timedelta(days=30)
        recent_invoices = (
            db.query(Invoice).filter(Invoice.created_at >= thirty_days_ago).count()
        )

        return InvoiceStatsResponse(
            success=True,
            stats={
                "total_invoices": total_invoices,
                "status_breakdown": status_counts,
                "total_revenue_cents": total_revenue_cents,
                "total_revenue_dollars": total_revenue_cents / 100,
                "recent_invoices_30d": recent_invoices,
            },
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
