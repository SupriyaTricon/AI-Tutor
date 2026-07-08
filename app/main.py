from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI

from app.core.database import close_pools, init_pools
from app.core.exceptions import register_exception_handlers
from app.core.logging import setup_logging
from app.modules.ingestion.router import router as ingestion_router
from app.modules.session.router import router as session_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Manage startup and shutdown of shared resources."""
    setup_logging()
    await init_pools()
    yield
    await close_pools()


app = FastAPI(
    title="AI Tutor Agent",
    description="Team 3 — real-time learning assistance with RAG and scope guardrails",
    version="0.1.0",
    lifespan=lifespan,
)

register_exception_handlers(app)

# Mount module routers
app.include_router(ingestion_router)
app.include_router(session_router)


@app.get("/health", tags=["health"])
async def health_check() -> dict[str, str]:
    return {"status": "ok"}
