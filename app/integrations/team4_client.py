"""
Team 4 (Assessment & Quiz) integration — pushes module/course completion
notifications so Team 4 can determine assessment eligibility.

Fire-and-forget: a failure here must never block or fail the caller's
request — Team 4's endpoint is best-effort from our side. Every push creates
a brand new record on Team 4's end (they never update existing ones), so
callers are responsible for only pushing once per genuine completion event.
"""
import logging
from datetime import date

import httpx
from pydantic import BaseModel

from app.core.config import settings

logger = logging.getLogger(__name__)


class EligibilityRequest(BaseModel):
    user_id: str
    user_name: str | None = None
    course_id: str
    course_name: str
    module_id: str | None = None
    module_name: str | None = None
    topics: list[str]
    difficulty: str
    completion_date: date


async def push_eligibility(payload: EligibilityRequest) -> bool:
    """POST a completion notification to Team 4. Returns True on success, False otherwise."""
    url = f"{settings.team4_api_base_url}/assessment/eligibility/"
    try:
        headers = {"Content-Type": "application/json"}
        if settings.team4_api_token:
            headers["Authorization"] = f"Bearer {settings.team4_api_token}"
        async with httpx.AsyncClient(timeout=settings.team4_api_timeout_seconds) as client:
            response = await client.post(
                url,
                json=payload.model_dump(mode="json"),
                headers=headers,
            )
            response.raise_for_status()
            return True
    except httpx.HTTPError as exc:
        logger.warning(
            "Team 4 eligibility push failed for user_id=%s course_id=%s (%s)",
            payload.user_id,
            payload.course_id,
            exc,
        )
        return False
