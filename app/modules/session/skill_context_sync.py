"""
Syncs the locally-cached skill_contexts row for a user+skill from Team 2's
roadmap API (see app.integrations.team2_client), which falls back to dummy
data when Team 2 is unavailable — so this always succeeds.

skill_name is derived from Team 1's shared data (skills_gap_analysis), since
Team 2's roadmap payload doesn't carry it. skill_level is preserved across
syncs — Team 2 doesn't own it, and it can be bumped locally by the Team 4
quiz-passed webhook (see session/router.py's quiz_result_webhook).
"""
import json
import logging
from dataclasses import dataclass
from uuid import UUID

import asyncpg

from app.integrations.team2_client import Team2Roadmap, fetch_roadmap
from app.modules.session.utils import parse_jsonb

logger = logging.getLogger(__name__)

DEFAULT_SKILL_LEVEL = "beginner"


@dataclass
class SyncedSkillContext:
    id: int
    skill_id: UUID
    user_id: UUID
    skill_name: str
    target_role: str | None
    roadmap_id: UUID | None
    allowed_topics: list[str]
    courses: list[dict]
    skill_level: str
    total_weeks: int
    roadmap_summary: str | None


def _derive_skill_name(skills_gap_analysis: object, fallback: str) -> str:
    """Team 1's skill name is nested under skillGaps[].skill — derive it if present."""
    parsed = parse_jsonb(skills_gap_analysis)
    if isinstance(parsed, dict):
        gaps = parsed.get("skillGaps")
        if isinstance(gaps, list) and gaps and isinstance(gaps[0], dict):
            skill = gaps[0].get("skill")
            if isinstance(skill, str) and skill.strip():
                return skill
    return fallback


def _extract_topics(roadmap: Team2Roadmap) -> list[str]:
    seen: dict[str, None] = {}
    for week in roadmap.plan.weeks:
        for skill in week.skills:
            seen.setdefault(skill, None)
    return list(seen.keys())


def _extract_courses(roadmap: Team2Roadmap) -> list[dict]:
    seen: dict[str, dict] = {}
    for week in roadmap.plan.weeks:
        for course in week.courses:
            seen.setdefault(
                course.course_id,
                {
                    "course_id": course.course_id,
                    "name": course.course_name,
                    "provider": course.provider,
                },
            )
    return list(seen.values())


def _safe_uuid(value: str | None) -> UUID | None:
    if not value:
        return None
    try:
        return UUID(value)
    except ValueError:
        return None


async def sync_skill_context(
    db: asyncpg.Connection,
    user_id: UUID,
    skill_id: UUID,
    skill_detail: dict,
) -> SyncedSkillContext:
    """
    Fetch the latest roadmap for a skill from Team 2 (dummy data on failure)
    and upsert the local skill_contexts cache row. Always succeeds.
    """
    existing = await db.fetchrow(
        "SELECT skill_level FROM skill_contexts WHERE user_id = $1 AND skill_id = $2",
        user_id,
        skill_id,
    )
    skill_level = existing["skill_level"] if existing else DEFAULT_SKILL_LEVEL

    target_role_hint = skill_detail.get("targeted_role")
    roadmap = await fetch_roadmap(str(user_id), str(skill_id), target_role_hint=target_role_hint)

    skill_name = _derive_skill_name(
        skill_detail.get("skills_gap_analysis"), fallback=roadmap.target_role or "Unknown skill"
    )
    allowed_topics = _extract_topics(roadmap)
    courses = _extract_courses(roadmap)
    roadmap_uuid = _safe_uuid(roadmap.roadmap_id)

    row = await db.fetchrow(
        """
        INSERT INTO skill_contexts (
            skill_id, user_id, skill_name, target_role, roadmap_id,
            allowed_topics, courses, skill_level, roadmap_summary, synced_at
        )
        VALUES ($1, $2, $3, $4, $5, $6::text[], $7::jsonb, $8, $9, now())
        ON CONFLICT (user_id, skill_id) DO UPDATE SET
            skill_name = EXCLUDED.skill_name,
            target_role = EXCLUDED.target_role,
            roadmap_id = EXCLUDED.roadmap_id,
            allowed_topics = EXCLUDED.allowed_topics,
            courses = EXCLUDED.courses,
            skill_level = EXCLUDED.skill_level,
            roadmap_summary = EXCLUDED.roadmap_summary,
            synced_at = now()
        RETURNING id, skill_id, user_id, skill_name, target_role, roadmap_id,
                  allowed_topics, courses, skill_level, roadmap_summary
        """,
        skill_id,
        user_id,
        skill_name,
        roadmap.target_role,
        roadmap_uuid,
        allowed_topics,
        json.dumps(courses),
        skill_level,
        roadmap.plan.summary,
    )
    if not row:
        raise RuntimeError(f"Failed to sync skill_context for user={user_id} skill={skill_id}.")

    return SyncedSkillContext(
        id=row["id"],
        skill_id=row["skill_id"],
        user_id=row["user_id"],
        skill_name=row["skill_name"],
        target_role=row["target_role"],
        roadmap_id=row["roadmap_id"],
        allowed_topics=list(row["allowed_topics"] or []),
        courses=parse_jsonb(row["courses"]) or [],
        skill_level=row["skill_level"],
        total_weeks=roadmap.plan.total_weeks,
        roadmap_summary=row["roadmap_summary"],
    )
