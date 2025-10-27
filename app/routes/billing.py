import logging
from fastapi import APIRouter, Depends, Header, HTTPException, Security, status
from fastapi.security import HTTPBearer
from sqlalchemy.orm import Session
from typing import Optional
from app.models.user import User
from app.models.usage_event import UsageEvent
from app.database.connection import get_db
from app.schemas.mcp_validation import ValidateUserRequest, ValidateUserResponse
from app.schemas.mcp_billing import TrackUsageRequest, TrackUsageResponse
from app.schemas.mcp_event import UsageEventResponse, GetUsageEventsResponse
from app.services.mcp_validation_service import MCPValidationService
from app.services.mcp_billing_service import BillingService
from app.utils.auth import verify_access_token
from environments.config import settings
from app.models.usage_event import EventType
from typing import List


logger = logging.getLogger(__name__)
router = APIRouter()

MCP_SERVER_API_KEY = settings.MCP_SERVER_API_KEY

jwt_scheme = HTTPBearer()


def decode_jwt_token(token: str) -> int:
    """Decode JWT and extract user_id (now supports RS256)"""
    payload = verify_access_token(token)
    
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )
    
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload: missing 'sub'",
        )
    return int(user_id)


@router.post("/validate-user", response_model=ValidateUserResponse)
def validate_user_for_mcp_operation(
    db: Session = Depends(get_db),
    token: str = Security(jwt_scheme),
    api_key: str = Header(..., alias="X-MCP-API-Key"),
):
    """
    Validate user for MCP operations.
    Requires:
      - JWT Bearer token (for user identity)
      - X-MCP-API-Key (for internal authentication)
    """
    if not api_key or api_key != MCP_SERVER_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing MCP Server API key",
        )

    user_id = decode_jwt_token(token.credentials)
    service = MCPValidationService(db)

    result = service.validate_user_for_mcp_operation(user_id)

    if not result.valid:
        error_map = {
            "USER_NOT_FOUND": (status.HTTP_404_NOT_FOUND, "User does not exist"),
            "NO_ACTIVE_SUBSCRIPTION": (
                status.HTTP_403_FORBIDDEN,
                "No active subscription found",
            ),
            "PLAN_NOT_FOUND": (
                status.HTTP_404_NOT_FOUND,
                "Subscription plan not found",
            ),
            "NO_TOKEN_BALANCE": (
                status.HTTP_402_PAYMENT_REQUIRED,
                "No token balance available",
            ),
            "NO_TOKENS_REMAINING": (
                status.HTTP_402_PAYMENT_REQUIRED,
                "User has no remaining tokens",
            ),
            "NO_TOKENS_OR_OPERATIONS_REMAINING": (
                status.HTTP_402_PAYMENT_REQUIRED,
                "No tokens or operations remaining",
            ),
            "OPERATIONS_LIMIT_EXCEEDED": (
                status.HTTP_402_PAYMENT_REQUIRED,
                "Monthly operation limit exceeded",
            ),
            "VALIDATION_ERROR": (
                status.HTTP_400_BAD_REQUEST,
                "Validation error occurred",
            ),
        }

        status_code, detail = error_map.get(
            result.error_code,
            (status.HTTP_400_BAD_REQUEST, result.error_message or "Validation failed"),
        )

        raise HTTPException(status_code=status_code, detail=detail)

    return result


@router.post("/track-usage", response_model=TrackUsageResponse)
def track_usage_event(
    request: TrackUsageRequest,
    db: Session = Depends(get_db),
    token: str = Security(jwt_scheme),
    api_key: str = Header(..., alias="X-MCP-API-Key"),
):
    if api_key != MCP_SERVER_API_KEY:
        raise HTTPException(status_code=401, detail="Invalid MCP API key")

    user_id = decode_jwt_token(token.credentials)
    service = BillingService(db)

    result = service.track_usage_event(user_id, request.event_type, request.quantity)

    return TrackUsageResponse(
        success=result["success"],
        message=result["message"],
        remaining_tokens=result.get("remaining_tokens"),
        remaining_operations=result.get("remaining_operations"),
    )


@router.get("/usage-events", response_model=GetUsageEventsResponse)
def get_usage_events(
    db: Session = Depends(get_db),
    token: str = Security(jwt_scheme),
):
    """
    Fetch usage events for the current authenticated user.
    Requires valid JWT and internal MCP API key.
    """

    token_user_id = decode_jwt_token(token.credentials)
    if not token_user_id:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    user = db.query(User).filter(User.id == token_user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    events = (
        db.query(UsageEvent)
        .filter(UsageEvent.user_id == token_user_id)
        .order_by(UsageEvent.created_at.desc())
        .all()
    )

    event_list = [
        UsageEventResponse(
            id=ev.id,
            event_type=ev.event_type,
            quantity=ev.quantity,
            lago_event_id=ev.lago_event_id,
            event_metadata=ev.event_metadata,
            created_at=ev.created_at,
        )
        for ev in events
    ]

    return GetUsageEventsResponse(user_id=token_user_id, events=event_list)


@router.get("/event_list")
def get_usage_event_types(
    token: str = Security(jwt_scheme),
):
    """
    Returns the available usage event types with descriptions.
    Requires a valid JWT token.
    """
    try:
        payload = jwt.decode(
            token.credentials, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM]
        )
        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token: missing 'sub'")
    except JWTError:
        raise HTTPException(status_code=401, detail="Missing or invalid token")

    event_descriptions = {
        EventType.TOKENS_CONSUMED: "Triggered when a user consumes relative MCP tokens (e.g., generating responses, LLM usage).",
        EventType.MCP_OPERATION: "Triggered when a user performs an MCP operation (e.g., booking, API call, or system action).",
    }

    return [
        {
            "event_type": event.value,
            "description": event_descriptions.get(event, "No description available."),
        }
        for event in EventType
    ]
