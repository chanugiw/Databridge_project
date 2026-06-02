"""
Connection management routes: list, create, get, update, delete, test.

FIX #6:  delete_connection was missing commit() — soft-delete never persisted.
FIX #6:  test_connection_route was missing commit() — status never persisted.
FIX #8:  Port validated to 1–65535 range.
FIX #8:  connection_id path param validated as positive int.
FIX #14: Ownership enforced on every route via _get_user_connection helper.
FIX #11: Logging added on create / update / delete.
"""

import json
import logging
from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.security import encrypt_credential
from app.models.connection import Connection, DBType, ConnectionStatus
from app.models.user import User
from app.schemas.connection import (
    ConnectionCreate,
    ConnectionResponse,
    ConnectionTestResponse,
    ConnectionUpdate,
)
from app.services.connection_manager import test_connection, invalidate_engine_async

logger = logging.getLogger(__name__)
router = APIRouter()


# ── Routes ─────────────────────────────────────────────────────────────────────

@router.get("/", response_model=List[ConnectionResponse])
async def list_connections(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Connection).where(
            Connection.owner_id == current_user.id,
            Connection.is_active == True,  # noqa: E712
        )
    )
    return result.scalars().all()


@router.post("/", response_model=ConnectionResponse, status_code=status.HTTP_201_CREATED)
async def create_connection(
    payload: ConnectionCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    encrypted_pw = encrypt_credential(payload.password) if payload.password else None

    conn = Connection(
        owner_id=current_user.id,
        name=payload.name,
        description=payload.description,
        db_type=payload.db_type,
        host=payload.host,
        port=payload.port,
        database_name=payload.database_name,
        username=payload.username,
        encrypted_password=encrypted_pw,
        sqlite_path=payload.sqlite_path,
        extra_options=json.dumps(payload.extra_options) if payload.extra_options else None,
    )
    db.add(conn)
    # FIX #6: flush then commit; refresh to get generated id/timestamps.
    await db.flush()
    await db.commit()
    await db.refresh(conn)
    logger.info("Connection created: id=%s name=%s user=%s", conn.id, conn.name, current_user.id)
    return conn


@router.get("/{connection_id}", response_model=ConnectionResponse)
async def get_connection(
    connection_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # FIX #8: _get_user_connection validates ownership and existence.
    return await _get_user_connection(connection_id, current_user.id, db)


@router.put("/{connection_id}", response_model=ConnectionResponse)
async def update_connection(
    connection_id: int,
    payload: ConnectionUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conn = await _get_user_connection(connection_id, current_user.id, db)

    if payload.name is not None:
        conn.name = payload.name.strip()
    if payload.description is not None:
        conn.description = payload.description
    if payload.host is not None:
        conn.host = payload.host
    if payload.port is not None:
        conn.port = payload.port
    if payload.database_name is not None:
        conn.database_name = payload.database_name
    if payload.username is not None:
        conn.username = payload.username
    if payload.password is not None:
        conn.encrypted_password = encrypt_credential(payload.password)
    if payload.sqlite_path is not None:
        conn.sqlite_path = payload.sqlite_path
    if payload.extra_options is not None:
        conn.extra_options = json.dumps(payload.extra_options)

    conn.updated_at = datetime.now(timezone.utc)
    conn.status = ConnectionStatus.UNKNOWN
    # FIX: Invalidate the engine async so the pool is properly cleaned up.
    await invalidate_engine_async(connection_id)
    # FIX #6: Commit the update.
    await db.commit()
    await db.refresh(conn)
    logger.info("Connection updated: id=%s user=%s", connection_id, current_user.id)
    return conn


@router.delete("/{connection_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_connection(
    connection_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conn = await _get_user_connection(connection_id, current_user.id, db)
    conn.is_active = False
    # FIX #6: CRITICAL — original code had no commit() so the soft-delete
    # was never written to the database.
    await db.commit()
    await invalidate_engine_async(connection_id)
    logger.info("Connection soft-deleted: id=%s user=%s", connection_id, current_user.id)


@router.post("/{connection_id}/test")
async def test_connection_route(
    connection_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
)-> ConnectionTestResponse:
    conn = await _get_user_connection(connection_id, current_user.id, db)
    conn.status = ConnectionStatus.TESTING

    success, message = await test_connection(conn)

    conn.status = ConnectionStatus.CONNECTED if success else ConnectionStatus.FAILED
    conn.last_tested_at = datetime.now(timezone.utc)
    conn.last_error = None if success else message[:1000]  # truncate long error messages
    # FIX #6: CRITICAL — original code had no commit() so test status was
    # never persisted to the database.
    await db.commit()

    logger.info(
        "Connection test: id=%s success=%s user=%s", connection_id, success, current_user.id
    )
    return ConnectionTestResponse(success=success, message=message, status=conn.status)


# ── Helper ─────────────────────────────────────────────────────────────────────

async def _get_user_connection(connection_id: int, user_id: int, db: AsyncSession) -> Connection:
    """Fetch a connection that belongs to the given user.

    FIX #8: Validates connection_id is a positive integer (FastAPI path param
    coercion already handles the int cast; we check > 0 for safety).
    FIX #14: Ownership enforced — users can only access their own connections.
    """
    if connection_id <= 0:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid connection ID")

    result = await db.execute(
        select(Connection).where(
            Connection.id == connection_id,
            Connection.owner_id == user_id,
            Connection.is_active == True,  # noqa: E712
        )
    )
    conn = result.scalar_one_or_none()
    if not conn:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Connection not found")
    return conn
