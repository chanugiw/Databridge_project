"""
Data discovery routes.
Allows users to explore database objects: schemas, tables, columns, previews.

FIX #7:  table_name path parameter validated against allowlist of safe chars
         to prevent SQL injection via URL path (e.g. ../../ or 1; DROP TABLE).
FIX #8:  limit/offset query params validated with explicit bounds.
FIX #11: Exception detail exposed only to authenticated users; raw DB errors
         logged server-side.
FIX #14: All routes go through _get_user_connection — no unauthenticated access.
"""

import logging
import re
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.routes.connections import _get_user_connection
from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.config import settings
from app.models.user import User
from app.schemas.database import (
    ColumnInfo,
    SchemaInfo,
    TableDetails,
    TableInfo,
    TablePreviewResponse,
)
from app.services.connection_manager import get_engine

logger = logging.getLogger(__name__)
router = APIRouter()

# ── Identifier safety ──────────────────────────────────────────────────────────
_SAFE_IDENT_RE = re.compile(r"^[a-zA-Z0-9_]+$")


def _assert_safe_identifier(value: str, label: str = "identifier") -> str:
    """FIX #7: Validate that a table/schema name contains only safe characters."""
    if not value or not _SAFE_IDENT_RE.match(value):
        raise HTTPException(
            status_code=422,
            detail=f"Invalid {label}: '{value}'. Only letters, numbers, and underscores are allowed.",
        )
    return value


# ── Routes ─────────────────────────────────────────────────────────────────────

@router.get("/{connection_id}/schemas", response_model=List[SchemaInfo])
async def list_schemas(
    connection_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conn = await _get_user_connection(connection_id, current_user.id, db)
    engine = get_engine(conn)

    try:
        async with engine.connect() as c:
            if conn.db_type.value == "postgresql":
                result = await c.execute(
                    text("SELECT schema_name FROM information_schema.schemata ORDER BY schema_name")
                )
                schemas = [SchemaInfo(name=row[0]) for row in result]
            elif conn.db_type.value == "mysql":
                result = await c.execute(text("SHOW DATABASES"))
                schemas = [SchemaInfo(name=row[0]) for row in result]
            else:
                schemas = [SchemaInfo(name="main")]
        return schemas
    except Exception as exc:
        logger.exception("list_schemas failed: connection_id=%s", connection_id)
        raise HTTPException(status_code=500, detail="Failed to list schemas") from exc


@router.get("/{connection_id}/tables", response_model=List[TableInfo])
async def list_tables(
    connection_id: int,
    schema: Optional[str] = Query(None, max_length=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # FIX #7: Validate schema name if provided.
    if schema:
        _assert_safe_identifier(schema, "schema name")

    conn = await _get_user_connection(connection_id, current_user.id, db)
    engine = get_engine(conn)

    try:
        async with engine.connect() as c:
            if conn.db_type.value == "postgresql":
                result = await c.execute(
                    text("""
                        SELECT table_schema, table_name, table_type
                        FROM information_schema.tables
                        WHERE table_schema = :schema
                        ORDER BY table_name
                    """),
                    {"schema": schema or "public"},
                )
                tables = [TableInfo(schema_name=r[0], table_name=r[1], table_type=r[2]) for r in result]

            elif conn.db_type.value == "mysql":
                result = await c.execute(
                    text("""
                        SELECT TABLE_SCHEMA, TABLE_NAME, TABLE_TYPE
                        FROM information_schema.TABLES
                        WHERE TABLE_SCHEMA = :db
                        ORDER BY TABLE_NAME
                    """),
                    {"db": schema or conn.database_name},
                )
                tables = [TableInfo(schema_name=r[0], table_name=r[1], table_type=r[2]) for r in result]

            else:
                result = await c.execute(
                    text("SELECT name, type FROM sqlite_master WHERE type IN ('table','view') ORDER BY name")
                )
                tables = [TableInfo(schema_name=None, table_name=r[0], table_type=r[1].upper()) for r in result]

        return tables
    except Exception as exc:
        logger.exception("list_tables failed: connection_id=%s", connection_id)
        raise HTTPException(status_code=500, detail="Failed to list tables") from exc


@router.get("/{connection_id}/tables/{table_name}/details", response_model=TableDetails)
async def get_table_details(
    connection_id: int,
    table_name: str,
    schema: Optional[str] = Query(None, max_length=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # FIX #7: Validate path params before they reach any SQL.
    _assert_safe_identifier(table_name, "table name")
    if schema:
        _assert_safe_identifier(schema, "schema name")

    conn = await _get_user_connection(connection_id, current_user.id, db)
    engine = get_engine(conn)

    try:
        async with engine.connect() as c:
            if conn.db_type.value == "postgresql":
                schema_name = schema or "public"
                col_result = await c.execute(
                    text("""
                        SELECT column_name, data_type, is_nullable, column_default
                        FROM information_schema.columns
                        WHERE table_schema = :schema AND table_name = :table
                        ORDER BY ordinal_position
                    """),
                    {"schema": schema_name, "table": table_name},
                )
                pk_result = await c.execute(
                    text("""
                        SELECT kcu.column_name
                        FROM information_schema.table_constraints tc
                        JOIN information_schema.key_column_usage kcu
                          ON tc.constraint_name = kcu.constraint_name
                         AND tc.table_schema    = kcu.table_schema
                        WHERE tc.constraint_type = 'PRIMARY KEY'
                          AND tc.table_schema    = :schema
                          AND tc.table_name      = :table
                    """),
                    {"schema": schema_name, "table": table_name},
                )
                # FIX #7: Table name is validated above; safe to quote here.
                count_result = await c.execute(
                    text(f'SELECT COUNT(*) FROM "{schema_name}"."{table_name}"')
                )

            elif conn.db_type.value == "mysql":
                db_name = schema or conn.database_name
                col_result = await c.execute(
                    text("""
                        SELECT COLUMN_NAME, DATA_TYPE, IS_NULLABLE, COLUMN_DEFAULT
                        FROM information_schema.COLUMNS
                        WHERE TABLE_SCHEMA = :db AND TABLE_NAME = :table
                        ORDER BY ORDINAL_POSITION
                    """),
                    {"db": db_name, "table": table_name},
                )
                pk_result = await c.execute(
                    text("""
                        SELECT COLUMN_NAME FROM information_schema.KEY_COLUMN_USAGE
                        WHERE TABLE_SCHEMA = :db AND TABLE_NAME = :table
                          AND CONSTRAINT_NAME = 'PRIMARY'
                    """),
                    {"db": db_name, "table": table_name},
                )
                # FIX #7: Validated above — safe to backtick-quote.
                count_result = await c.execute(text(f"SELECT COUNT(*) FROM `{table_name}`"))

            else:  # SQLite
                col_result = await c.execute(text(f"PRAGMA table_info('{table_name}')"))
                pk_result = None
                count_result = await c.execute(text(f'SELECT COUNT(*) FROM "{table_name}"'))

            pks: set[str] = set()
            if conn.db_type.value == "sqlite":
                raw_cols = col_result.fetchall()
                columns = [
                    ColumnInfo(
                        name=row[1],
                        type=row[2],
                        nullable=not bool(row[3]),
                        default=str(row[4]) if row[4] is not None else None,
                        primary_key=bool(row[5]),
                    )
                    for row in raw_cols
                ]
                pks = {c.name for c in columns if c.primary_key}
            else:
                raw_cols = col_result.fetchall()
                pk_rows = pk_result.fetchall() if pk_result else []
                pks = {r[0] for r in pk_rows}
                columns = [
                    ColumnInfo(
                        name=row[0],
                        type=row[1],
                        nullable=row[2] == "YES",
                        default=str(row[3]) if row[3] is not None else None,
                        primary_key=row[0] in pks,
                    )
                    for row in raw_cols
                ]

            row_count = count_result.scalar()

        return TableDetails(
            schema_name=schema,
            table_name=table_name,
            columns=columns,
            primary_keys=list(pks),
            row_count=row_count,
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("get_table_details failed: connection_id=%s table=%s", connection_id, table_name)
        raise HTTPException(status_code=500, detail="Failed to get table details") from exc


@router.get("/{connection_id}/tables/{table_name}/preview", response_model=TablePreviewResponse)
async def preview_table(
    connection_id: int,
    table_name: str,
    schema: Optional[str] = Query(None, max_length=100),
    # FIX #8: Explicit bounds on limit and offset.
    limit: int = Query(default=50, ge=1, le=settings.MAX_PREVIEW_ROWS),
    offset: int = Query(default=0, ge=0, le=1_000_000),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # FIX #7: Validate path params.
    _assert_safe_identifier(table_name, "table name")
    if schema:
        _assert_safe_identifier(schema, "schema name")

    conn = await _get_user_connection(connection_id, current_user.id, db)
    engine = get_engine(conn)

    try:
        async with engine.connect() as c:
            # FIX #7: Table names are validated — safe to quote directly.
            # limit/offset are bound integers — no injection risk.
            if conn.db_type.value == "postgresql":
                schema_name = schema or "public"
                q = f'SELECT * FROM "{schema_name}"."{table_name}" LIMIT :lim OFFSET :off'
            elif conn.db_type.value == "mysql":
                q = f"SELECT * FROM `{table_name}` LIMIT :lim OFFSET :off"
            else:
                q = f'SELECT * FROM "{table_name}" LIMIT :lim OFFSET :off'

            result = await c.execute(text(q), {"lim": limit, "off": offset})
            rows = result.fetchall()
            columns = list(result.keys())

        return {
            "columns": columns,
            "rows": [
                {col: (str(v) if v is not None else None) for col, v in zip(columns, row)}
                for row in rows
            ],
            "count": len(rows),
            "limit": limit,
            "offset": offset,
        }
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("preview_table failed: connection_id=%s table=%s", connection_id, table_name)
        raise HTTPException(status_code=500, detail="Failed to preview table") from exc
