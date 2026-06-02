"""
Connection manager service.
Builds and caches SQLAlchemy async engines from Connection model records.

FIX #15: invalidate_engine_async properly awaits engine.dispose() so all
         pooled connections are cleanly closed (no resource leaks).
FIX #7:  Password and username are URL-encoded before embedding in the URL
         so special characters do not break the DSN or inject extra segments.
FIX #11: Logging on cache hits, misses, and disposal.
"""

import json
import logging
from typing import Optional
from urllib.parse import quote_plus

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.core.security import decrypt_credential
from app.models.connection import Connection, DBType

logger = logging.getLogger(__name__)

# In-memory engine cache: { connection_id: AsyncEngine }
_engine_cache: dict[int, AsyncEngine] = {}


def build_url(conn: Connection, password: Optional[str] = None) -> str:
    """Build the database DSN from connection fields.

    FIX #7: Username and password are percent-encoded so special chars
    (e.g. @, /, ?) do not break the URL structure.
    """
    if conn.db_type == DBType.SQLITE:
        path = conn.sqlite_path or conn.database_name
        return f"sqlite+aiosqlite:///{path}"

    pw = quote_plus(password or "")
    user = quote_plus(conn.username or "")
    host = conn.host or "localhost"
    port = conn.port or _default_port(conn.db_type)
    db = conn.database_name

    if conn.db_type == DBType.POSTGRESQL:
        return f"postgresql+asyncpg://{user}:{pw}@{host}:{port}/{db}"
    elif conn.db_type == DBType.MYSQL:
        return f"mysql+aiomysql://{user}:{pw}@{host}:{port}/{db}"
    elif conn.db_type == DBType.MSSQL:
        return f"mssql+aioodbc://{user}:{pw}@{host}:{port}/{db}?driver=ODBC+Driver+18+for+SQL+Server"
    else:
        raise ValueError(f"Unsupported DB type: {conn.db_type}")


def _default_port(db_type: DBType) -> int:
    return {
        DBType.POSTGRESQL: 5432,
        DBType.MYSQL: 3306,
        DBType.MSSQL: 1433,
    }.get(db_type, 5432)


def get_engine(conn: Connection) -> AsyncEngine:
    """Return a (cached) async engine for the connection.

    Engines are cached by connection ID for reuse across requests.
    Call invalidate_engine_async() when a connection is updated or deleted.
    """
    if conn.id in _engine_cache:
        logger.debug("Engine cache hit: connection_id=%s", conn.id)
        return _engine_cache[conn.id]

    password = ""
    if conn.encrypted_password:
        try:
            password = decrypt_credential(conn.encrypted_password)
        except Exception:
            logger.warning("Could not decrypt password for connection id=%s", conn.id)

    url = build_url(conn, password)

    extra: dict = {}
    if conn.extra_options:
        try:
            extra = json.loads(conn.extra_options)
        except Exception:
            logger.warning("Invalid extra_options JSON for connection id=%s", conn.id)

    engine = create_async_engine(url, pool_pre_ping=True, **extra)
    _engine_cache[conn.id] = engine
    logger.debug("Engine created: connection_id=%s type=%s", conn.id, conn.db_type)
    return engine


def invalidate_engine(connection_id: int) -> None:
    """Remove engine from cache (sync version — does NOT dispose the pool).

    Prefer invalidate_engine_async() when in an async context.
    """
    if connection_id in _engine_cache:
        _engine_cache.pop(connection_id)
        logger.debug("Engine cache invalidated (sync): connection_id=%s", connection_id)


async def invalidate_engine_async(connection_id: int) -> None:
    """Remove engine from cache and properly dispose its connection pool.

    FIX #15: Always prefer this over the sync version in async routes so
    that open DB connections are cleanly returned/closed before the engine
    is GC'd.
    """
    if connection_id in _engine_cache:
        engine = _engine_cache.pop(connection_id)
        try:
            await engine.dispose()
            logger.debug("Engine disposed: connection_id=%s", connection_id)
        except Exception as exc:
            logger.warning("Error disposing engine for connection_id=%s: %s", connection_id, exc)


async def test_connection(conn: Connection) -> tuple[bool, str]:
    """Attempt to connect and run SELECT 1.  Returns (success, message)."""
    try:
        engine = get_engine(conn)
        async with engine.connect() as c:
            await c.execute(text("SELECT 1"))
        return True, "Connection successful"
    except Exception as exc:
        # Invalidate the potentially broken engine so a fresh one is built next time.
        await invalidate_engine_async(conn.id)
        error_msg = str(exc)
        # Truncate long driver error messages but keep them useful.
        if len(error_msg) > 500:
            error_msg = error_msg[:500] + "…"
        return False, error_msg
