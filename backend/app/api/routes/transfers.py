"""
Transfer job routes: create, list, get, cancel, logs.

FIX #9:  asyncio.wait_for wraps the background transfer with a configurable
         timeout to prevent runaway jobs.
FIX #8:  limit/offset query params validated with Query() bounds.
FIX #15: Background task uses a fresh isolated session to avoid race conditions
         with the request session.
FIX #11: Structured logging throughout.
FIX #6:  All DB writes are followed by explicit commit().
"""

import asyncio
import json
import logging
from typing import List

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.routes.connections import _get_user_connection
from app.core.database import get_db, AsyncSessionLocal
from app.core.config import settings
from app.core.deps import get_current_user
from app.models.connection import Connection
from app.models.transfer import TransferJob, TransferLog, TransferStatus
from app.models.user import User
from app.schemas.transfer import (
    CancelTransferResponse,
    TransferCreate,
    TransferJobResponse,
    TransferLogResponse,
)
from app.services.transfer_service import execute_transfer

logger = logging.getLogger(__name__)
router = APIRouter()


# ── Routes ─────────────────────────────────────────────────────────────────────

@router.get("/", response_model=List[TransferJobResponse])
async def list_transfers(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    # FIX #8: Validated bounds on pagination params.
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    result = await db.execute(
        select(TransferJob)
        .where(TransferJob.created_by == current_user.id)
        .order_by(TransferJob.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return [_job_to_response(j) for j in result.scalars().all()]


@router.post("/", response_model=TransferJobResponse, status_code=201)
async def create_transfer(
    payload: TransferCreate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Verify both connections exist and belong to this user.
    src = await _get_user_connection(payload.source_connection_id, current_user.id, db)
    dst = await _get_user_connection(payload.destination_connection_id, current_user.id, db)

    job = TransferJob(
        created_by=current_user.id,
        source_connection_id=src.id,
        destination_connection_id=dst.id,
        source_table=payload.source_table,
        source_schema=payload.source_schema,
        destination_table=payload.destination_table,
        destination_schema=payload.destination_schema,
        column_mapping=json.dumps(payload.column_mapping) if payload.column_mapping else None,
        filter_clause=payload.filter_clause,
        create_table_if_missing=payload.create_table_if_missing,
        truncate_destination=payload.truncate_destination,
    )
    db.add(job)
    # FIX #6: Explicit commit before background task reads the job.
    await db.flush()
    await db.commit()
    await db.refresh(job)
    logger.info("Transfer job created: id=%s user=%s", job.id, current_user.id)

    # FIX #9/#15: Background task with timeout runs in its own isolated session.
    background_tasks.add_task(_run_transfer_background, job.id, src.id, dst.id)

    return _job_to_response(job)


@router.get("/{job_id}", response_model=TransferJobResponse)
async def get_transfer(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return _job_to_response(await _get_user_job(job_id, current_user.id, db))


@router.post("/{job_id}/cancel")
async def cancel_transfer(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
)-> CancelTransferResponse:
    job = await _get_user_job(job_id, current_user.id, db)
    if job.status not in (TransferStatus.PENDING, TransferStatus.RUNNING):
        raise HTTPException(400, "Job is not cancellable in its current state")
    job.status = TransferStatus.CANCELLED
    # FIX #6: Commit the cancellation.
    await db.commit()
    logger.info("Transfer job cancelled: id=%s user=%s", job_id, current_user.id)
    return CancelTransferResponse(message="Cancellation requested")


@router.get("/{job_id}/logs", response_model=List[TransferLogResponse])
async def get_transfer_logs(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    # FIX #8: Bounded pagination.
    limit: int = Query(default=500, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
):
    job = await _get_user_job(job_id, current_user.id, db)
    result = await db.execute(
        select(TransferLog)
        .where(TransferLog.job_id == job.id)
        .order_by(TransferLog.created_at.asc())
        .limit(limit)
        .offset(offset)
    )
    return [
        TransferLogResponse(
            id=log.id,
            level=log.level,
            message=log.message,
            created_at=log.created_at.isoformat(),
        )
        for log in result.scalars().all()
    ]


# ── Helpers ─────────────────────────────────────────────────────────────────────

async def _get_user_job(job_id: int, user_id: int, db: AsyncSession) -> TransferJob:
    if job_id <= 0:
        raise HTTPException(status_code=422, detail="Invalid job ID")
    result = await db.execute(
        select(TransferJob).where(
            TransferJob.id == job_id,
            TransferJob.created_by == user_id,
        )
    )
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(404, "Transfer job not found")
    return job


async def _run_transfer_background(job_id: int, src_conn_id: int, dst_conn_id: int):
    """Background task: fresh session + configurable timeout.

    FIX #9:  asyncio.wait_for enforces TRANSFER_TIMEOUT_SECONDS.
    FIX #15: Uses its own session — no shared state with the request session.
    """
    async with AsyncSessionLocal() as session:
        try:
            result = await session.execute(select(TransferJob).where(TransferJob.id == job_id))
            job = result.scalar_one_or_none()
            if not job:
                logger.error("Background task: job id=%s not found", job_id)
                return

            # Re-check cancellation before starting.
            if job.status == TransferStatus.CANCELLED:
                logger.info("Job id=%s was cancelled before it started", job_id)
                return

            src_result = await session.execute(select(Connection).where(Connection.id == src_conn_id))
            dst_result = await session.execute(select(Connection).where(Connection.id == dst_conn_id))
            src_conn = src_result.scalar_one_or_none()
            dst_conn = dst_result.scalar_one_or_none()

            if not src_conn or not dst_conn:
                logger.error("Background task: connections not found for job id=%s", job_id)
                return

            # FIX #9: Wrap with timeout.
            timeout = settings.TRANSFER_TIMEOUT_SECONDS
            try:
                await asyncio.wait_for(
                    execute_transfer(job, src_conn, dst_conn, session),
                    timeout=float(timeout),
                )
            except asyncio.TimeoutError:
                from datetime import datetime, timezone
                job.status = TransferStatus.FAILED
                job.error_message = f"Transfer timed out after {timeout} seconds"
                job.completed_at = datetime.now(timezone.utc)
                logger.error("Transfer job id=%s timed out after %ss", job_id, timeout)

            # FIX #6: Commit all job status / log updates written by execute_transfer.
            await session.commit()

        except Exception as exc:
            logger.exception("Unexpected error in background transfer job id=%s", job_id)
            try:
                await session.rollback()
            except Exception:
                pass


def _job_to_response(j: TransferJob) -> TransferJobResponse:
    return TransferJobResponse(
        id=j.id,
        source_connection_id=j.source_connection_id,
        destination_connection_id=j.destination_connection_id,
        source_table=j.source_table,
        source_schema=j.source_schema,
        destination_table=j.destination_table,
        destination_schema=j.destination_schema,
        status=j.status,
        rows_transferred=j.rows_transferred,
        rows_failed=j.rows_failed,
        error_message=j.error_message,
        started_at=j.started_at.isoformat() if j.started_at else None,
        completed_at=j.completed_at.isoformat() if j.completed_at else None,
        created_at=j.created_at.isoformat(),
    )
