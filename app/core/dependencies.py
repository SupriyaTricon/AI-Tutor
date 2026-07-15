import logging
from typing import Annotated, Any
from uuid import UUID

import asyncpg
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.auth import decode_unverified_claims, verify_supabase_jwt
from app.core.config import settings
from app.core.database import get_shared_db, get_team3_db
from app.models.shared import User

import logging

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


def _user_from_claims(payload: dict) -> User:
    """Build a read-only User from Supabase JWT claims.

    All identity fields come straight from the verified token payload — no DB
    lookup is required. Fields not present in Supabase tokens (reports_to) are
    left empty.
    """
    from datetime import datetime, timezone
    from uuid import UUID

    sub = payload.get("sub")
    if not sub:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token is missing the subject (sub) claim.",
        )

    user_metadata = payload.get("user_metadata") or {}
    app_metadata = payload.get("app_metadata") or {}
    role = (
        user_metadata.get("role")
        or app_metadata.get("role")
        or "employee"
    )

    created_at = datetime.now(tz=timezone.utc)
    iat = payload.get("iat")
    if isinstance(iat, (int, float)):
        created_at = datetime.fromtimestamp(iat, tz=timezone.utc)

    try:
        user_id = UUID(str(sub))
    except (ValueError, TypeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token subject is not a valid user id.",
        ) from exc

    return User(
        user_id=user_id,
        gmail=payload.get("email", ""),
        user_role=str(role),
        reports_to=None,
        created_at=created_at,
        username=user_metadata.get("username"),
    )


async def current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(_bearer)],
) -> User:
    """
    Resolve the authenticated user from the bearer token.

    Validates the Supabase JWT signature and extracts identity claims. No DB
    lookup is needed — all required fields come from the token payload.

    When SUPABASE_JWT_SECRET is not configured, or the token is signed with an
    asymmetric key (new Supabase projects use ES256, which the legacy HS256
    secret cannot verify), the signature is not checked in the development
    environment — the token claims are read as-is so the frontend can be tested
    locally. In non-development environments a verification failure is rejected.
    """
    token = credentials.credentials

    payload: dict | None = None
    verify_error: ValueError | None = None

    if settings.supabase_jwt_secret:
        try:
            payload = verify_supabase_jwt(token)
        except ValueError as exc:
            verify_error = exc

    if payload is None:
        if settings.environment == "development":
            if verify_error is not None:
                logger.warning(
                    "JWT signature verification failed (%s) — accepting UNVERIFIED "
                    "token claims (development mode only). Do not use in production.",
                    verify_error,
                )
            else:
                logger.warning(
                    "SUPABASE_JWT_SECRET not set — accepting UNVERIFIED token claims "
                    "(development mode only). Do not use this in production."
                )
            try:
                payload = decode_unverified_claims(token)
            except ValueError as exc:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail=str(exc),
                ) from exc
        elif verify_error is not None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=str(verify_error),
            ) from verify_error
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Authentication is not configured on the server.",
            )

    return _user_from_claims(payload)

