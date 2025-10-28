from typing import Optional

from pydantic import BaseModel


class ValidateUserRequest(BaseModel):
    """Request from MCP Server to validate user for operations"""

    pass


class ValidateUserResponse(BaseModel):
    """Response to MCP Server with validation results"""

    valid: bool
    plan_type: Optional[str] = None
    remaining_operations: Optional[int] = None
    remaining_tokens: Optional[int] = None
    plan_name: Optional[str] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None

    class Config:
        from_attributes = True


class MCPValidationError(BaseModel):
    """Error response for MCP validation"""

    error_code: str
    error_message: str
    action: str
    user_id: Optional[int] = None
