"""Database connection API schemas."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.connection import ConnectionStatus, DBType


class ConnectionBase(BaseModel):
    """Shared fields for connection create/update payloads."""

    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    host: str | None = None
    port: int | None = None
    database_name: str = Field(min_length=1)
    username: str | None = None
    sqlite_path: str | None = None
    extra_options: dict[str, Any] | None = None

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        """Normalize connection display name."""
        return value.strip()

    @field_validator("port", mode="before")
    @classmethod
    def validate_port(cls, value: int | None) -> int | None:
        """Validate TCP port range when provided."""
        if value is not None and (value < 1 or value > 65535):
            raise ValueError("Port must be between 1 and 65535")
        return value


class ConnectionCreate(ConnectionBase):
    """Payload for creating a connection."""

    db_type: DBType
    password: str | None = None


class ConnectionUpdate(BaseModel):
    """Payload for updating an existing connection."""

    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    host: str | None = None
    port: int | None = None
    database_name: str | None = None
    username: str | None = None
    password: str | None = None
    sqlite_path: str | None = None
    extra_options: dict[str, Any] | None = None

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str | None) -> str | None:
        """Normalize connection display name when provided."""
        if value is None:
            return value
        return value.strip()

    @field_validator("port", mode="before")
    @classmethod
    def validate_port(cls, value: int | None) -> int | None:
        """Validate TCP port range when provided."""
        if value is not None and (value < 1 or value > 65535):
            raise ValueError("Port must be between 1 and 65535")
        return value


class ConnectionResponse(BaseModel):
    """Connection resource returned from API routes."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    db_type: DBType
    host: str | None
    port: int | None
    database_name: str
    username: str | None
    sqlite_path: str | None
    status: ConnectionStatus
    last_tested_at: datetime | None
    last_error: str | None
    created_at: datetime
    updated_at: datetime


class ConnectionTestResponse(BaseModel):
    """Response for connection test endpoint."""

    success: bool
    message: str
    status: ConnectionStatus
