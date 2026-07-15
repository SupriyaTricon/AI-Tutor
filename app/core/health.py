import logging
import time

from fastapi import APIRouter, Depends, Query

from app.core.config import settings
from app.core.database import get_shared_db, get_team3_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/health", tags=["health"])


@router.get("")
async def health_check(
    verbose: bool = Query(False, description="Include DB connectivity checks"),
    team3_db=Depends(get_team3_db),
    shared_db=Depends(get_shared_db),
) -> dict:
    """
    Health check endpoint.

    - Basic check: GET /health
    - Full check:  GET /health?verbose=true
    """
    result: dict = {
        "status": "ok",
        "version": "0.1.0",
        "environment": settings.environment,
    }

    if not verbose:
        return result

    checks: dict = {}

    # Check team3 DB
    t0 = time.monotonic()
    try:
        await team3_db.fetchval("SELECT 1")
        checks["team3_db"] = {
            "status": "ok",
            "latency_ms": round((time.monotonic() - t0) * 1000, 2),
        }
    except Exception as e:
        logger.error("team3_db health check failed: %s", e)
        checks["team3_db"] = {"status": "error", "detail": str(e)}
        result["status"] = "degraded"

    # Check shared DB or Supabase HTTP API
    t0 = time.monotonic()
    try:
        if shared_db is not None:
            await shared_db.fetchval("SELECT 1")
            checks["shared_db"] = {
                "status": "ok",
                "type": "postgres_direct",
                "latency_ms": round((time.monotonic() - t0) * 1000, 2),
            }
        else:
            raise RuntimeError("Shared DB connection is not configured.")
    except Exception as e:
        logger.error("shared_db health check failed: %s", e)
        checks["shared_db"] = {"status": "error", "detail": str(e)}
        result["status"] = "degraded"

    result["checks"] = checks
    return result
