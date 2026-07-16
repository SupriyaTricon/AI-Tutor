import asyncpg
import pytest_asyncio

from app.core.config import settings


@pytest_asyncio.fixture
async def db_conn():
    """Yield a database connection wrapped in a transaction that is rolled back after the test."""
    conn = await asyncpg.connect(dsn=settings.database_url_team3)
    tx = conn.transaction()
    await tx.start()
    try:
        yield conn
    finally:
        await tx.rollback()
        await conn.close()
