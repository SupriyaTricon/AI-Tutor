from typing import Annotated

import asyncpg
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.database import get_shared_db, get_team3_db
from app.models.shared import Employee

# Re-export DB dependencies for use in routers
SharedDB = Annotated[asyncpg.Connection, Depends(get_shared_db)]
Team3DB = Annotated[asyncpg.Connection, Depends(get_team3_db)]

_bearer = HTTPBearer()


async def current_employee(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(_bearer)],
    shared_db: SharedDB,
) -> Employee:
    """
    Resolve the authenticated employee from the bearer token.

    TODO: implement actual token validation (JWT or session lookup).
    For now this is a placeholder that raises 401 unconditionally.
    """
    # TODO: validate credentials.credentials (JWT or API key)
    # TODO: look up employee in shared DB
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication not yet implemented",
    )
