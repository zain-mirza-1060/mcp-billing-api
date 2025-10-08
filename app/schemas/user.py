from typing import Optional

from pydantic import BaseModel, EmailStr


class UserCreate(BaseModel):
    email: EmailStr
    password: str


class UserBase(BaseModel):
    id: int
    email: str
    lago_customer_id: Optional[str]
    assigned_plan: str

    class Config:
        from_attributes = True


class UserResponse(UserBase):
    """Used after signup"""

    pass


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class TokenResponse(UserBase):
    """Used after signin, includes token"""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
