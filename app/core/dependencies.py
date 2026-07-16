import logging
from typing import Annotated, Any
from uuid import UUID

import asyncpg
from fastapi import Depends

from app.core.database import get_shared_db, get_team3_db

logger = logging.getLogger(__name__)


class SharedClient:
    """
    Client for accessing the read-only shared database tables.

    In production the shared DB is a separate Supabase instance owned by the
    platform team; locally it's mocked as a `shared` schema inside the same
    Postgres instance as the Team 3 DB (see migrations/versions/0eb9e2a9919f).
    """

    def __init__(self, conn: asyncpg.Connection | None = None) -> None:
        self.conn = conn

    async def _schema(self) -> str:
        if not self.conn:
            raise RuntimeError("Shared DB connection is not configured.")
        schema_exists = await self.conn.fetchval(
            "SELECT EXISTS(SELECT 1 FROM information_schema.schemata WHERE schema_name = 'shared')"
        )
        return "shared" if schema_exists else "public"

    async def fetchrow(self, query: str, *args: object) -> asyncpg.Record | None:
        if not self.conn:
            raise RuntimeError("Shared DB connection is not configured.")
        return await self.conn.fetchrow(query, *args)

    async def fetch(self, query: str, *args: object) -> list[asyncpg.Record]:
        if not self.conn:
            raise RuntimeError("Shared DB connection is not configured.")
        return await self.conn.fetch(query, *args)

    async def verify_skill_exists(self, skill_id: UUID) -> bool:
        schema = await self._schema()
        row = await self.fetchrow(
            f"SELECT 1 FROM {schema}.user_skill_details WHERE skill_id = $1",
            skill_id,
        )
        return row is not None

    async def get_user_details(self, user_id: UUID) -> dict[str, Any] | None:
        schema = await self._schema()
        row = await self.fetchrow(
            f"SELECT * FROM {schema}.users WHERE user_id = $1",
            user_id,
        )
        return dict(row) if row else None

    async def get_user_skill_detail(self, user_id: UUID, skill_id: UUID) -> dict[str, Any] | None:
        """Fetch a single user_skill_details row (used to check skill ownership)."""
        schema = await self._schema()
        row = await self.fetchrow(
            f"SELECT * FROM {schema}.user_skill_details WHERE user_id = $1 AND skill_id = $2",
            user_id,
            skill_id,
        )
        return dict(row) if row else None

    async def get_user_skill_details(self, user_id: UUID) -> list[dict[str, Any]]:
        """Fetch all user_skill_details rows for a user (used for the roadmaps dropdown)."""
        schema = await self._schema()
        rows = await self.fetch(
            f"SELECT * FROM {schema}.user_skill_details WHERE user_id = $1",
            user_id,
        )
        return [dict(r) for r in rows]


async def get_shared_client(
    db: asyncpg.Connection | None = Depends(get_shared_db),  # noqa: B008
) -> SharedClient:
    return SharedClient(conn=db)


# Re-export DB dependencies for use in routers
SharedDB = Annotated[SharedClient, Depends(get_shared_client)]
Team3DB = Annotated[asyncpg.Connection, Depends(get_team3_db)]
