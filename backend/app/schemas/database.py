"""Database discovery API schemas."""

from pydantic import BaseModel, Field


class SchemaInfo(BaseModel):
    """Database schema/catalog descriptor."""

    name: str


class TableInfo(BaseModel):
    """Database table/view descriptor."""

    schema_name: str | None
    table_name: str
    table_type: str


class ColumnInfo(BaseModel):
    """Database column descriptor."""

    name: str
    type: str
    nullable: bool
    default: str | None
    primary_key: bool


class TableDetails(BaseModel):
    """Detailed table metadata."""

    schema_name: str | None
    table_name: str
    columns: list[ColumnInfo]
    primary_keys: list[str]
    row_count: int | None


class TablePreviewResponse(BaseModel):
    """Paginated preview for table rows."""

    columns: list[str]
    rows: list[dict[str, str | None]]
    count: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)
