import asyncpg
import pytest_asyncio

from app.core.config import settings


@pytest_asyncio.fixture
async def db_conn():
    """Yield a database connection wrapped in a transaction that is rolled back after the test."""
    conn = await asyncpg.connect(dsn=settings.database_url_team3)
    tx = conn.transaction()
    await tx.start()

    # Ensure mock shared user_skill_details table exists for the test run
    await conn.execute("""
        CREATE SCHEMA IF NOT EXISTS shared;
        CREATE TABLE IF NOT EXISTS shared.user_skill_details (
            skill_id UUID NOT NULL,
            user_id UUID NOT NULL,
            "current_role" VARCHAR(255),
            targeted_role VARCHAR(255),
            skills_assessment JSONB,
            skills_gap_analysis JSONB,
            role_alignment VARCHAR(255),
            resume_path VARCHAR(255),
            is_skill_path_completed VARCHAR(50),
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
        );
    """)

    try:
        yield conn
    finally:
        await tx.rollback()
        await conn.close()
