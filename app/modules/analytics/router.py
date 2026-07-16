"""Analytics router — read-only /tutor/analytics/* endpoints for Team 5."""
from datetime import date, timedelta
from uuid import UUID

from fastapi import APIRouter, Query

from app.core.dependencies import SharedDB, Team3DB
from app.modules.analytics.schemas import OverviewResponse, UserSkillsResponse, UserSummaryResponse
from app.modules.analytics.service import AnalyticsService

router = APIRouter(prefix="/tutor/analytics", tags=["analytics"])


@router.get("/user/{user_id}/summary", response_model=UserSummaryResponse)
async def get_user_summary(
    user_id: UUID,
    db: Team3DB,
    shared_db: SharedDB,
) -> UserSummaryResponse:
    """User engagement summary."""
    svc = AnalyticsService(db, shared_db)
    return await svc.user_summary(user_id)


@router.get("/user/{user_id}/skills", response_model=UserSkillsResponse)
async def get_user_skills(
    user_id: UUID,
    db: Team3DB,
    shared_db: SharedDB,
) -> UserSkillsResponse:
    """Per-skill interaction breakdown."""
    svc = AnalyticsService(db, shared_db)
    return await svc.user_skills(user_id)


@router.get("/overview", response_model=OverviewResponse)
async def get_overview(
    db: Team3DB,
    shared_db: SharedDB,
    from_: date | None = Query(None, alias="from"),
    to: date | None = Query(None),
) -> OverviewResponse:
    """Platform-wide tutor usage stats. Defaults to the last 30 days."""
    to_date = to or date.today()
    from_date = from_ or (to_date - timedelta(days=30))
    svc = AnalyticsService(db, shared_db)
    return await svc.overview(from_date, to_date)
