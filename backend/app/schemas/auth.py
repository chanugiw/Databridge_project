"""Authentication API schemas."""

from pydantic import BaseModel, EmailStr, Field

from app.schemas.user import UserCreate


class RegisterRequest(UserCreate):
    """Registration payload schema."""


class LoginRequest(BaseModel):
    """Login payload schema."""

    email: EmailStr
    password: str = Field(min_length=1)


class RefreshRequest(BaseModel):
    """Token refresh payload schema."""

    refresh_token: str = Field(min_length=1)


class TokenResponse(BaseModel):
    """JWT token response schema."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
