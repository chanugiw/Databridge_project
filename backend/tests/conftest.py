"""Shared pytest fixtures for DataBridge backend tests."""

from __future__ import annotations

from pathlib import Path
from typing import AsyncGenerator, Generator

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.database import Base, get_db
from app.core.deps import get_current_user
from app.core.security import hash_password
from app.main import app
from app.models.user import User

TEST_DB_PATH = Path(__file__).resolve().parent / "test_databridge.db"
TEST_DATABASE_URL = f"sqlite+aiosqlite:///{TEST_DB_PATH.as_posix()}"

engine = create_async_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    pool_pre_ping=True,
)
TestingSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)


async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
    """Provide an isolated async test DB session."""
    async with TestingSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def override_get_current_user() -> User:
    """Resolve a deterministic test user for authenticated endpoints."""
    async with TestingSessionLocal() as session:
        result = await session.execute(select(User).where(User.email == "tester@databridge.local"))
        user = result.scalar_one_or_none()
        if user is None:
            raise RuntimeError("Test user not initialized")
        return user


@pytest_asyncio.fixture(scope="session", autouse=True)
async def setup_test_database() -> AsyncGenerator[None, None]:
    """Initialize and tear down the test database schema and seed data."""
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with TestingSessionLocal() as session:
        user = User(
            email="tester@databridge.local",
            username="tester",
            hashed_password=hash_password("StrongPass123"),
            is_active=True,
            is_admin=False,
        )
        session.add(user)
        await session.commit()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_get_current_user

    yield

    app.dependency_overrides.clear()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()

    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
    """FastAPI TestClient using dependency overrides from session fixtures."""
    with TestClient(app) as test_client:
        yield test_client
