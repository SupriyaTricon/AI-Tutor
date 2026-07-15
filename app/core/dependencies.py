import logging
from typing import Annotated, Any
from uuid import UUID

import asyncpg
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.database import get_shared_db, get_team3_db
from app.models.shared import User

logger = logging.getLogger(__name__)


class SharedClient:
    """
    Client for accessing the read-only shared database tables.
    Supports direct database connection.
    """

    def __init__(self, conn: asyncpg.Connection | None = None) -> None:
        self.conn = conn

    async def verify_skill_exists(self, skill_id: UUID) -> bool:
        if self.conn:
            return await self._verify_skill_sql(skill_id)
        else:
            raise RuntimeError("Shared DB connection is not configured.")

    async def _verify_skill_sql(self, skill_id: UUID) -> bool:
        if not self.conn:
            return False
        # Check if 'shared' schema exists, fallback to 'public' if not
        schema_exists = await self.conn.fetchval(
            "SELECT EXISTS(SELECT 1 FROM information_schema.schemata WHERE schema_name = 'shared')"
        )
        schema = "shared" if schema_exists else "public"
        row = await self.conn.fetchrow(
            f"SELECT 1 FROM {schema}.user_skill_details WHERE skill_id = $1",
            skill_id,
        )
        return row is not None

    async def get_user_details(self, user_id: UUID) -> dict[str, Any] | None:
        if self.conn:
            return await self._get_user_sql(user_id)
        else:
            raise RuntimeError("Shared DB connection is not configured.")

    async def _get_user_sql(self, user_id: UUID) -> dict[str, Any] | None:
        if not self.conn:
            return None
        # Check if 'shared' schema exists, fallback to 'public' if not
        schema_exists = await self.conn.fetchval(
            "SELECT EXISTS(SELECT 1 FROM information_schema.schemata WHERE schema_name = 'shared')"
        )
        schema = "shared" if schema_exists else "public"
        row = await self.conn.fetchrow(
            f"SELECT * FROM {schema}.users WHERE user_id = $1",
            user_id,
        )
        return dict(row) if row else None


async def get_shared_client(
    db: asyncpg.Connection | None = Depends(get_shared_db),  # noqa: B008
) -> SharedClient:
    return SharedClient(conn=db)


# Re-export DB dependencies for use in routers
SharedDB = Annotated[SharedClient, Depends(get_shared_client)]
Team3DB = Annotated[asyncpg.Connection, Depends(get_team3_db)]

_bearer = HTTPBearer()


async def current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(_bearer)],
    shared_db: SharedDB,
) -> User:
    """
    Resolve the authenticated user from the bearer token.

    TODO: implement actual token validation (JWT or session lookup).
    For now this is a placeholder that raises 401 unconditionally.
    """
    # TODO: validate credentials.credentials (JWT or API key)
    # TODO: look up user in shared.users
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication not yet implemented",
    )
