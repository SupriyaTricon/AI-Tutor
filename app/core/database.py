import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import asyncpg

from app.core.config import settings

logger = logging.getLogger(__name__)

# Module-level pool references — initialised during app lifespan
_shared_pool: asyncpg.Pool | None = None
_team3_pool: asyncpg.Pool | None = None


async def init_pools() -> None:
    """Create asyncpg connection pools. Called on app startup.
    Pools are skipped if the corresponding DATABASE_URL is not configured.
    """
    global _shared_pool, _team3_pool

    if settings.database_url_shared:
        logger.info("Initialising shared database connection pool")
        _shared_pool = await asyncpg.create_pool(
            dsn=settings.database_url_shared,
            min_size=2,
            max_size=10,
        )
    else:
        logger.warning("DATABASE_URL_SHARED not set — shared DB pool skipped")

    if settings.database_url_shared:
        try:
            _shared_pool = await asyncpg.create_pool(
                dsn=settings.database_url_shared,
                min_size=2,
                max_size=10,
            )
        except Exception as e:
            logger.warning("Could not initialize shared DB pool: %s. Assuming HTTP API usage.", e)
    else:
        logger.info(
            "Shared DB connection DSN not provided. Assuming HTTP API usage for shared data."
        )

    logger.info("Database initialisation complete")


async def close_pools() -> None:
    """Close asyncpg connection pools. Called on app shutdown."""
    if _shared_pool:
        await _shared_pool.close()
    if _team3_pool:
        await _team3_pool.close()

    logger.info("Database connection pools closed")


def get_team3_pool() -> asyncpg.Pool | None:
    """Return the global Team 3 (read/write) connection pool.

    Returns None when DATABASE_URL_TEAM3 is not configured. Used by services
    (e.g. M3 retrieval) that run outside FastAPI's dependency-injection context
    and need to acquire a short-lived connection on demand.
    """
    return _team3_pool

async def get_shared_db() -> AsyncGenerator[asyncpg.Connection | None, None]:
    """Yield a connection from the shared (read-only) pool or None if not configured."""
    if _shared_pool is None:
        yield None
        return
    async with _shared_pool.acquire() as conn:
        yield conn


async def get_team3_db() -> AsyncGenerator[asyncpg.Connection | None, None]:
    """Yield a connection from the Team 3 (read/write) pool.
    Yields None when DATABASE_URL_TEAM3 is not configured."""
    if _team3_pool is None:
        yield None
        return
    async with _team3_pool.acquire() as conn:
        yield conn


@asynccontextmanager
async def team3_db_context() -> AsyncGenerator[asyncpg.Connection, None]:
    """Yield a connection from the Team 3 pool for background tasks."""
    if _team3_pool is None:
        raise RuntimeError("Team 3 DB pool is not initialised")
    async with _team3_pool.acquire() as conn:
        yield conn
