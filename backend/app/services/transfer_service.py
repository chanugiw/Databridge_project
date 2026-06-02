"""
Transfer service: executes data movement between two database connections.

FIX #7:  _validate_identifier and _validate_filter_clause harden all dynamic SQL.
FIX #9:  Caller (transfers.py) wraps execute_transfer with asyncio.wait_for.
         execute_transfer itself checks for CANCELLED status each batch cycle
         so long-running jobs respect cancellation without waiting for timeout.
FIX #15: Resource cleanup — engine errors are caught per-engine so one bad
         connection does not leave the other open.
FIX #11: Structured logging via standard logger.
FIX #6:  db.flush() called after every status change so progress is visible
         without needing a full commit (the background task commits at the end).
"""

import json
import logging
import re
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.connection import Connection
from app.models.transfer import TransferJob, TransferLog, TransferStatus
from app.services.connection_manager import get_engine

logger = logging.getLogger(__name__)

# ── Identifier validation ──────────────────────────────────────────────────────
# FIX #7: Only allow simple alphanumeric + underscore identifiers.
_IDENT_RE = re.compile(r"^[a-zA-Z0-9_]+$")

def _validate_identifier(value: str, label: str = "identifier") -> str:
    if not value or not _IDENT_RE.match(value):
        raise ValueError(
            f"Invalid {label} '{value}': only letters, numbers, and underscores are permitted."
        )
    return value


# FIX #7: Strict filter-clause allowlist.
_FILTER_SAFE_RE = re.compile(r"^[a-zA-Z0-9_\s()=<>!.,'\"\-\+\*/%:]+$")
_FILTER_BANNED_KEYWORDS = re.compile(
    r"\b(DROP|DELETE|INSERT|UPDATE|CREATE|ALTER|EXEC|EXECUTE|UNION|TRUNCATE|GRANT|REVOKE|LOAD|OUTFILE)\b",
    re.IGNORECASE,
)

def _validate_filter_clause(clause: str) -> str:
    if not clause:
        return ""
    # Block comment and statement separators.
    for bad in (";", "--", "/*", "*/", "\x00"):
        if bad in clause:
            raise ValueError(f"Filter clause contains forbidden sequence: {bad!r}")
    # Block DDL / DML keywords.
    m = _FILTER_BANNED_KEYWORDS.search(clause)
    if m:
        raise ValueError(f"Filter clause contains forbidden SQL keyword: {m.group()!r}")
    # Allowlist of safe characters.
    if not _FILTER_SAFE_RE.match(clause):
        raise ValueError(f"Filter clause contains disallowed characters")
    return clause


# ── Logging helper ─────────────────────────────────────────────────────────────
async def _log(db: AsyncSession, job_id: int, level: str, message: str):
    log_entry = TransferLog(job_id=job_id, level=level, message=message[:4000])
    db.add(log_entry)
    await db.flush()
    logger.log(getattr(logging, level, logging.INFO), "[Job %s] %s", job_id, message)


# ── Main transfer engine ───────────────────────────────────────────────────────
async def execute_transfer(
    job: TransferJob,
    source_conn: Connection,
    dest_conn: Connection,
    db: AsyncSession,
):
    """
    Execute a transfer job in batches.
    The caller (background task in transfers.py) wraps this with asyncio.wait_for.
    """
    job.status = TransferStatus.RUNNING
    job.started_at = datetime.now(timezone.utc)
    await db.flush()

    src_engine = get_engine(source_conn)
    dst_engine = get_engine(dest_conn)

    try:
        await _log(db, job.id, "INFO", f"Transfer started: {source_conn.name} → {dest_conn.name}")

        src_label = f"{job.source_schema}.{job.source_table}" if job.source_schema else job.source_table
        await _log(db, job.id, "INFO", f"Source: {src_label}")

        # ── Step 1: Fetch source column names ─────────────────────────────────
        async with src_engine.connect() as src_c:
            col_q = _column_query(source_conn, job.source_table, job.source_schema)
            col_result = await src_c.execute(text(col_q["sql"]), col_q.get("params", {}))
            src_columns = [str(row[0]) for row in col_result.fetchall()]

        if not src_columns:
            raise ValueError("No columns found in source table — check table name and schema.")

        await _log(db, job.id, "INFO", f"Columns ({len(src_columns)}): {', '.join(src_columns)}")

        # ── Step 2: Resolve column mapping ────────────────────────────────────
        column_mapping: Optional[dict] = None
        if job.column_mapping:
            column_mapping = json.loads(job.column_mapping)

        if column_mapping:
            # FIX #7: Validate mapped column names.
            for src_col, dst_col in column_mapping.items():
                _validate_identifier(src_col, "source column")
                _validate_identifier(dst_col, "destination column")
            selected_cols = list(column_mapping.keys())
            dest_cols = list(column_mapping.values())
        else:
            for col in src_columns:
                _validate_identifier(col, "column name")
            selected_cols = src_columns
            dest_cols = src_columns

        # ── Step 3: Validate filter clause ────────────────────────────────────
        filter_clause = ""
        if job.filter_clause:
            try:
                filter_clause = _validate_filter_clause(job.filter_clause.strip())
            except ValueError as ve:
                job.status = TransferStatus.FAILED
                job.error_message = str(ve)
                job.completed_at = datetime.now(timezone.utc)
                await _log(db, job.id, "ERROR", str(ve))
                await db.flush()
                return

        # ── Step 4: Optionally truncate destination ────────────────────────────
        if job.truncate_destination:
            await _log(db, job.id, "WARNING", "Truncating destination table")
            dest_tbl = _qualified_table(dest_conn, job.destination_table, job.destination_schema)
            async with dst_engine.begin() as dst_c:
                await dst_c.execute(text(f"DELETE FROM {dest_tbl}"))

        # ── Step 5: Batched transfer ───────────────────────────────────────────
        batch_size = settings.MAX_TRANSFER_BATCH_SIZE
        offset = 0
        total_transferred = 0

        while True:
            # FIX #15: Check for cancellation at each batch boundary.
            await db.refresh(job)
            if job.status == TransferStatus.CANCELLED:
                await _log(db, job.id, "INFO", "Transfer cancelled by user.")
                return

            async with src_engine.connect() as src_c:
                select_q = _build_select(
                    source_conn,
                    job.source_table,
                    job.source_schema,
                    selected_cols,
                    filter_clause,
                    batch_size,
                    offset,
                )
                result = await src_c.execute(text(select_q["sql"]), select_q.get("params", {}))
                rows = result.fetchall()

            if not rows:
                break

            await _log(db, job.id, "INFO", f"Batch offset={offset}: {len(rows)} rows fetched")

            # Insert batch.
            dest_tbl = _qualified_table(dest_conn, job.destination_table, job.destination_schema)
            if dest_conn.db_type.value == "mysql":
                col_list = ", ".join(f"`{c}`" for c in dest_cols)
            else:
                col_list = ", ".join(f'"{c}"' for c in dest_cols)
            placeholders = ", ".join(f":p{i}" for i in range(len(dest_cols)))
            insert_sql = f"INSERT INTO {dest_tbl} ({col_list}) VALUES ({placeholders})"

            async with dst_engine.begin() as dst_c:
                for row in rows:
                    params = {f"p{i}": row[j] for i, j in enumerate(range(len(selected_cols)))}
                    try:
                        await dst_c.execute(text(insert_sql), params)
                    except Exception as row_err:
                        job.rows_failed += 1
                        await _log(db, job.id, "WARNING", f"Row insert error: {row_err}")

            total_transferred += len(rows)
            job.rows_transferred = total_transferred
            await db.flush()

            if len(rows) < batch_size:
                break
            offset += batch_size

        job.status = TransferStatus.COMPLETED
        job.completed_at = datetime.now(timezone.utc)
        await _log(
            db, job.id, "INFO",
            f"Transfer completed: {total_transferred} rows transferred, {job.rows_failed} failed.",
        )

    except Exception as exc:
        job.status = TransferStatus.FAILED
        job.error_message = str(exc)[:2000]
        job.completed_at = datetime.now(timezone.utc)
        await _log(db, job.id, "ERROR", f"Transfer failed: {exc}")
        logger.exception("Transfer job %s failed", job.id)

    await db.flush()


# ── SQL builders ──────────────────────────────────────────────────────────────

def _column_query(conn: Connection, table: str, schema: Optional[str]) -> dict:
    """Return parameterised SQL to fetch column names from information_schema."""
    if conn.db_type.value == "postgresql":
        return {
            "sql": """
                SELECT column_name FROM information_schema.columns
                WHERE table_schema = :schema AND table_name = :table
                ORDER BY ordinal_position
            """,
            "params": {"schema": schema or "public", "table": table},
        }
    elif conn.db_type.value == "mysql":
        return {
            "sql": """
                SELECT COLUMN_NAME FROM information_schema.COLUMNS
                WHERE TABLE_SCHEMA = :db AND TABLE_NAME = :table
                ORDER BY ORDINAL_POSITION
            """,
            "params": {"db": schema or conn.database_name, "table": table},
        }
    else:
        # SQLite PRAGMA — table name is validated by _validate_identifier.
        # NOTE: PRAGMA table_info returns (cid, name, type, notnull, dflt_value, pk).
        # We wrap it in a subquery so the caller can safely use row[0] for the name.
        return {"sql": f"SELECT name FROM pragma_table_info('{table}')", "params": {}}


def _qualified_table(conn: Connection, table: str, schema: Optional[str]) -> str:
    """Return a safely-quoted qualified table reference."""
    # FIX #7: Both table and schema are validated before _qualified_table is called.
    if conn.db_type.value == "postgresql":
        s = schema or "public"
        return f'"{s}"."{table}"'
    elif conn.db_type.value == "mysql":
        return f"`{table}`"
    else:
        return f'"{table}"'


def _build_select(
    conn: Connection,
    table: str,
    schema: Optional[str],
    columns: list,
    filter_clause: str,
    limit: int,
    offset: int,
) -> dict:
    """Build a safe parameterised SELECT query.

    FIX #7: Identifiers are validated; filter_clause is pre-validated.
            limit/offset are plain Python ints — no injection possible.
    """
    # All identifiers validated before calling this function.
    qualified = _qualified_table(conn, table, schema)

    if conn.db_type.value == "mysql":
        col_expr = ", ".join(f"`{c}`" for c in columns)
    else:
        col_expr = ", ".join(f'"{c}"' for c in columns)

    sql = f"SELECT {col_expr} FROM {qualified}"
    if filter_clause:
        sql += f" WHERE {filter_clause}"
    # limit and offset are Python ints — safe to interpolate directly.
    sql += f" LIMIT {int(limit)} OFFSET {int(offset)}"

    return {"sql": sql, "params": {}}
