"""
Authentication contract schemas.
"""

from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class UserRegisterRequest(BaseModel):
    """Request to register a new user."""

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=100)


class UserLoginRequest(BaseModel):
    """Request to login."""

    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    """Response containing JWT tokens."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds


class RefreshTokenRequest(BaseModel):
    """Request to refresh access token."""

    refresh_token: str


class UserResponse(BaseModel):
    """User information response."""

    id: str
    email: EmailStr
    full_name: str
    created_at: datetime
    is_active: bool

    class Config:
        from_attributes = True
