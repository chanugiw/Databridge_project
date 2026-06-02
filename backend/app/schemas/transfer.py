"""Transfer job API schemas."""

import re

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.transfer import TransferStatus


class TransferCreate(BaseModel):
    """Payload for creating a transfer job."""

    source_connection_id: int = Field(gt=0)
    destination_connection_id: int = Field(gt=0)
    source_table: str
    source_schema: str | None = None
    destination_table: str
    destination_schema: str | None = None
    column_mapping: dict[str, str] | None = None
    filter_clause: str | None = None
    create_table_if_missing: bool = True
    truncate_destination: bool = False

    @field_validator("source_table", "destination_table")
    @classmethod
    def validate_table_name(cls, value: str) -> str:
        """Validate SQL identifier used as table name."""
        if not value or not re.match(r"^[a-zA-Z0-9_]+$", value):
            raise ValueError(
                f"Table name '{value}' is invalid. Only letters, numbers, and underscores allowed."
            )
        return value

    @field_validator("source_schema", "destination_schema", mode="before")
    @classmethod
    def validate_schema_name(cls, value: str | None) -> str | None:
        """Validate SQL identifier used as schema name."""
        if value is not None and not re.match(r"^[a-zA-Z0-9_]+$", value):
            raise ValueError(f"Schema name '{value}' is invalid.")
        return value

    @model_validator(mode="after")
    def check_different_connections(self) -> "TransferCreate":
        """Reject self-transfer jobs."""
        if self.source_connection_id == self.destination_connection_id:
            raise ValueError("Source and destination connections must be different")
        return self


class TransferJobResponse(BaseModel):
    """Transfer job representation used by API responses."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    source_connection_id: int
    destination_connection_id: int
    source_table: str
    source_schema: str | None
    destination_table: str
    destination_schema: str | None
    status: TransferStatus
    rows_transferred: int
    rows_failed: int
    error_message: str | None
    started_at: str | None
    completed_at: str | None
    created_at: str


class TransferLogResponse(BaseModel):
    """Transfer log entry response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    level: str
    message: str
    created_at: str


class CancelTransferResponse(BaseModel):
    """Cancellation acknowledgement response."""

    message: str
