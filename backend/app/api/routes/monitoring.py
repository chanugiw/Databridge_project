"""
Monitoring routes: overview stats, recent activity, connection health.

FIX #8: recent-transfers limit validated (1–100).
FIX #14: All endpoints require authentication and are scoped to the current user.
"""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.connection import Connection, ConnectionStatus
from app.models.transfer import TransferJob, TransferStatus
from app.models.user import User

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/overview")
async def get_overview(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Dashboard stats scoped to the current user."""
    conn_result = await db.execute(
        select(
            func.count(Connection.id).label("total"),
            func.sum(case((Connection.status == ConnectionStatus.CONNECTED, 1), else_=0)).label("connected"),
            func.sum(case((Connection.status == ConnectionStatus.FAILED, 1), else_=0)).label("failed"),
        ).where(
            Connection.owner_id == current_user.id,
            Connection.is_active == True,  # noqa: E712
        )
    )
    conn_stats = conn_result.one()

    job_result = await db.execute(
        select(
            func.count(TransferJob.id).label("total"),
            func.sum(case((TransferJob.status == TransferStatus.COMPLETED, 1), else_=0)).label("completed"),
            func.sum(case((TransferJob.status == TransferStatus.FAILED, 1), else_=0)).label("failed"),
            func.sum(case((TransferJob.status == TransferStatus.RUNNING, 1), else_=0)).label("running"),
            func.coalesce(func.sum(TransferJob.rows_transferred), 0).label("total_rows"),
        ).where(TransferJob.created_by == current_user.id)
    )
    job_stats = job_result.one()

    return {
        "connections": {
            "total": conn_stats.total or 0,
            "connected": int(conn_stats.connected or 0),
            "failed": int(conn_stats.failed or 0),
        },
        "transfers": {
            "total": job_stats.total or 0,
            "completed": int(job_stats.completed or 0),
            "failed": int(job_stats.failed or 0),
            "running": int(job_stats.running or 0),
            "total_rows_transferred": int(job_stats.total_rows or 0),
        },
    }


@router.get("/recent-transfers")
async def get_recent_transfers(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    # FIX #8: Bound limit parameter.
    limit: int = Query(default=10, ge=1, le=100),
):
    result = await db.execute(
        select(TransferJob)
        .where(TransferJob.created_by == current_user.id)
        .order_by(TransferJob.created_at.desc())
        .limit(limit)
    )
    jobs = result.scalars().all()

    conn_ids = {j.source_connection_id for j in jobs} | {j.destination_connection_id for j in jobs}
    conn_result = await db.execute(
        select(Connection.id, Connection.name).where(Connection.id.in_(conn_ids))
    )
    conn_names = {row[0]: row[1] for row in conn_result}

    return [
        {
            "id": j.id,
            "source": conn_names.get(j.source_connection_id, str(j.source_connection_id)),
            "destination": conn_names.get(j.destination_connection_id, str(j.destination_connection_id)),
            "source_table": j.source_table,
            "destination_table": j.destination_table,
            "status": j.status,
            "rows_transferred": j.rows_transferred,
            "started_at": j.started_at.isoformat() if j.started_at else None,
            "completed_at": j.completed_at.isoformat() if j.completed_at else None,
            "created_at": j.created_at.isoformat(),
        }
        for j in jobs
    ]


@router.get("/connection-health")
async def get_connection_health(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Connection).where(
            Connection.owner_id == current_user.id,
            Connection.is_active == True,  # noqa: E712
        )
    )
    connections = result.scalars().all()

    return [
        {
            "id": c.id,
            "name": c.name,
            "db_type": c.db_type,
            "status": c.status,
            "last_tested_at": c.last_tested_at.isoformat() if c.last_tested_at else None,
            "last_error": c.last_error,
        }
        for c in connections
    ]
