"""
Internal application database.
Uses SQLAlchemy async with SQLite (easily swapped for PostgreSQL in production).

FIX #6: get_db() correctly commits on success and rolls back on exception.
        Previously the commit happened *after* yield which meant it ran
        inside the except block when an exception was raised, masking errors.
"""

import logging

from sqlalchemy.ext.asyncio import (
    create_async_engine,
    AsyncSession,
    async_sessionmaker,
)
from sqlalchemy.orm import DeclarativeBase
from app.core.config import settings

logger = logging.getLogger(__name__)

# Connection args: only `check_same_thread` is relevant for SQLite.
_connect_args = (
    {"check_same_thread": False} if "sqlite" in settings.DATABASE_URL else {}
)

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    connect_args=_connect_args,
    # FIX #9: SQLite pool settings; for PG/MySQL use NullPool or QueuePool.
    pool_pre_ping=True,
)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)


class Base(DeclarativeBase):
    pass


async def init_db() -> None:
    """Create all tables on startup (idempotent)."""
    from app.models import user, connection, transfer  # noqa: ensure models are imported
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables ensured.")


# FIX #6: Correct commit / rollback pattern.
# The previous implementation called commit() *after* the yield which ran
# during exception handling — wrong.  The correct pattern is:
#   1. yield the session
#   2. if no exception  → commit
#   3. if exception     → rollback, re-raise
#   4. always           → close
async def get_db():
    """FastAPI dependency: yields an async session with proper transaction handling."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
