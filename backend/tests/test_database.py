"""Database connectivity and schema initialization tests."""

import pytest
from sqlalchemy import text

from tests.conftest import engine


@pytest.mark.asyncio
async def test_database_connectivity() -> None:
    """The test database should accept a simple probe query."""
    async with engine.connect() as connection:
        result = await connection.execute(text("SELECT 1"))

    assert result.scalar() == 1


@pytest.mark.asyncio
async def test_users_table_exists() -> None:
    """Model metadata should be created in the test database."""
    async with engine.connect() as connection:
        result = await connection.execute(
            text("SELECT name FROM sqlite_master WHERE type='table' AND name='users'")
        )

    assert result.scalar() == "users"
