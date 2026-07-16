from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import close_pools, init_pools
from app.core.exceptions import register_exception_handlers
from app.core.health import router as health_router
from app.core.logging import setup_logging
from app.modules.analytics.router import router as analytics_router
from app.modules.ingestion.router import router as ingestion_router
from app.modules.retrieval.router import router as retrieval_router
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

# Allow the frontend (levelup-skill-profiler) to call the API from the browser
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount module routers
app.include_router(health_router)
app.include_router(ingestion_router)
app.include_router(retrieval_router)
app.include_router(session_router)
app.include_router(analytics_router)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host=settings.host, port=settings.port, reload=True)
