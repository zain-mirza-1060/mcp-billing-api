from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.services.usage_service import UsageService
from app.utils.auth import get_current_user

router = APIRouter()


@router.get("/usage/summary")
def get_usage_summary(
    period: str = Query("current", description="Period: 'current' or 'last'"),
    live: bool = Query(
        True, description="Force live Lago data; fallback to DB if unavailable"
    ),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Get a comprehensive, real-time usage summary for the current user.
    Always tries to fetch **live data from Lago first**, then falls back to DB if needed.

    Includes metrics for:
    - tokens_consumed
    - mcp_operations
    """
    try:
        usage_service = UsageService(db)
        result = usage_service.get_usage_summary(current_user["id"], period=period)

        if "error" in result:
            raise HTTPException(status_code=404, detail=result["error"])

        return result

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Error fetching usage summary: {str(e)}"
        )


@router.get("/usage/timeseries")
def get_usage_timeseries(
    metric: str = Query(
        ..., description="Metric: 'tokens_consumed' or 'mcp_operations'"
    ),
    period: str = Query("30d", description="Period: '7d', '30d', or '90d'"),
    live: bool = Query(
        True, description="Force live Lago data; fallback to DB if unavailable"
    ),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Get time series usage data (real-time) for the given metric.

    Metrics:
    - tokens_consumed
    - mcp_operations
    """
    try:
        valid_metrics = ["tokens_consumed", "mcp_operations"]
        if metric not in valid_metrics:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid metric. Must be one of: {', '.join(valid_metrics)}",
            )

        valid_periods = ["7d", "30d", "90d"]
        if period not in valid_periods:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid period. Must be one of: {', '.join(valid_periods)}",
            )

        usage_service = UsageService(db)
        result = usage_service.get_usage_timeseries(current_user["id"], metric, period)

        if "error" in result:
            raise HTTPException(status_code=404, detail=result["error"])

        return result

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Error fetching usage timeseries: {str(e)}"
        )


@router.get("/usage/limits")
def get_usage_limits(
    live: bool = Query(
        True, description="Force live Lago data; fallback to DB if unavailable"
    ),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Get current plan limits and live usage status.

    - Fetches Lago data first (tokens + operations)
    - Falls back to DB if Lago is unavailable
    """
    try:
        usage_service = UsageService(db)
        result = usage_service.get_usage_limits(current_user["id"])

        if "error" in result:
            raise HTTPException(status_code=404, detail=result["error"])

        return result

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Error fetching usage limits: {str(e)}"
        )
