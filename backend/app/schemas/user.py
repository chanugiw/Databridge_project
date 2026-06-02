"""User-related API schemas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class UserCreate(BaseModel):
    """Payload for creating a user account."""

    email: EmailStr
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=8)

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        """Trim and validate supported username characters."""
        value = value.strip()
        import re

        if not re.match(r"^[a-zA-Z0-9_.-]+$", value):
            raise ValueError(
                "Username may only contain letters, numbers, underscores, dots, and hyphens"
            )
        return value


class UserResponse(BaseModel):
    """Public user profile returned by API routes."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    username: str
    is_admin: bool
    created_at: datetime
