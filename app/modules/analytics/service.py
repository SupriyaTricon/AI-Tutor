"""
Analytics service — read-only aggregates over the Team 3 DB for Team 5.

total_users / active_users are scoped to users who have interacted with the
tutor (i.e. have at least one row in `sessions`), not the platform-wide user
count — Team 3 doesn't own the shared `users` table and can't assume it's
reachable from an analytics context.
"""
import logging
from datetime import UTC, date, datetime, time
from uuid import UUID

import asyncpg

from app.core.dependencies import SharedClient
from app.modules.analytics.schemas import (
    OverviewResponse,
    PeriodRange,
    SkillBreakdown,
    TopSkill,
    TopUngroundedSkill,
    UserSkillsResponse,
    UserSummaryResponse,
)

logger = logging.getLogger(__name__)


def _safe_div(numerator: float, denominator: float) -> float:
    return numerator / denominator if denominator else 0.0


class AnalyticsService:
    def __init__(self, db: asyncpg.Connection, shared_db: SharedClient) -> None:
        self.db = db
        self.shared_db = shared_db

    async def user_summary(self, user_id: UUID) -> UserSummaryResponse:
        row = await self.db.fetchrow(
            """
            SELECT
                COUNT(DISTINCT s.id) AS total_sessions,
                COUNT(m.id) AS total_messages,
                COUNT(m.id) FILTER (WHERE m.role = 'user') AS total_questions_asked,
                COUNT(m.id) FILTER (WHERE m.role = 'assistant') AS total_assistant,
                COUNT(m.id) FILTER (WHERE m.role = 'assistant' AND m.grounded) AS total_grounded,
                MIN(s.created_at) AS first_interaction,
                MAX(m.created_at) AS last_interaction
            FROM sessions s
            LEFT JOIN messages m ON m.session_id = s.id
            WHERE s.user_id = $1
            """,
            user_id,
        )
        total_sessions = row["total_sessions"] or 0
        total_messages = row["total_messages"] or 0
        total_assistant = row["total_assistant"] or 0
        total_grounded = row["total_grounded"] or 0

        docs_uploaded = await self.db.fetchval(
            "SELECT COUNT(*) FROM documents WHERE uploaded_by = $1", user_id
        )

        feedback_row = await self.db.fetchrow(
            """
            SELECT COUNT(*) AS given, COUNT(*) FILTER (WHERE rating = 'up') AS ups
            FROM feedback WHERE user_id = $1
            """,
            user_id,
        )
        feedback_given = feedback_row["given"] or 0
        ups = feedback_row["ups"] or 0

        active_skills = await self.db.fetchval(
            "SELECT COUNT(DISTINCT skill_id) FROM sessions "
            "WHERE user_id = $1 AND status = 'active'",
            user_id,
        )

        skill_details = await self.shared_db.get_user_skill_details(user_id)
        completed_skills = sum(
            1 for d in skill_details if str(d.get("is_skill_path_completed", "")).lower() == "yes"
        )

        return UserSummaryResponse(
            user_id=user_id,
            total_sessions=total_sessions,
            total_messages=total_messages,
            total_questions_asked=row["total_questions_asked"] or 0,
            total_documents_uploaded=docs_uploaded or 0,
            avg_messages_per_session=_safe_div(total_messages, total_sessions),
            grounded_response_rate=_safe_div(total_grounded, total_assistant),
            feedback_given=feedback_given,
            thumbs_up_rate=_safe_div(ups, feedback_given),
            first_interaction=row["first_interaction"],
            last_interaction=row["last_interaction"],
            active_skills_count=active_skills or 0,
            completed_skills_count=completed_skills,
        )

    async def user_skills(self, user_id: UUID) -> UserSkillsResponse:
        rows = await self.db.fetch(
            """
            SELECT
                s.skill_id,
                sc.skill_name,
                sc.skill_level,
                sc.target_role,
                COUNT(DISTINCT s.id) AS session_count,
                COUNT(m.id) AS total_messages,
                COUNT(m.id) FILTER (WHERE m.role = 'user') AS total_questions,
                COUNT(m.id) FILTER (WHERE m.role = 'assistant') AS total_assistant,
                COUNT(m.id) FILTER (WHERE m.role = 'assistant' AND m.grounded) AS total_grounded,
                MAX(m.created_at) AS last_interaction
            FROM sessions s
            JOIN skill_contexts sc ON sc.id = s.skill_context_id
            LEFT JOIN messages m ON m.session_id = s.id
            WHERE s.user_id = $1
            GROUP BY s.skill_id, sc.skill_name, sc.skill_level, sc.target_role
            """,
            user_id,
        )

        skills = []
        for r in rows:
            skill_id = r["skill_id"]
            docs_uploaded = await self.db.fetchval(
                "SELECT COUNT(*) FROM documents WHERE uploaded_by = $1 AND skill_id = $2",
                user_id,
                skill_id,
            )
            feedback_row = await self.db.fetchrow(
                """
                SELECT COUNT(*) AS given, COUNT(*) FILTER (WHERE f.rating = 'up') AS ups
                FROM feedback f
                JOIN messages m ON m.id = f.message_id
                JOIN sessions s2 ON s2.id = m.session_id
                WHERE s2.user_id = $1 AND s2.skill_id = $2
                """,
                user_id,
                skill_id,
            )
            given = feedback_row["given"] or 0
            ups = feedback_row["ups"] or 0
            blocks = await self.db.fetchval(
                "SELECT COUNT(*) FROM guardrail_logs "
                "WHERE user_id = $1 AND skill_id = $2 AND result = 'blocked'",
                user_id,
                skill_id,
            )
            total_assistant = r["total_assistant"] or 0
            total_grounded = r["total_grounded"] or 0
            skills.append(
                SkillBreakdown(
                    skill_id=skill_id,
                    skill_name=r["skill_name"],
                    skill_level=r["skill_level"],
                    target_role=r["target_role"],
                    session_count=r["session_count"] or 0,
                    total_messages=r["total_messages"] or 0,
                    total_questions=r["total_questions"] or 0,
                    documents_uploaded=docs_uploaded or 0,
                    grounded_response_rate=_safe_div(total_grounded, total_assistant),
                    thumbs_up_rate=_safe_div(ups, given),
                    last_interaction=r["last_interaction"],
                    top_topics_asked=[],
                    guardrail_blocks=blocks or 0,
                )
            )
        return UserSkillsResponse(user_id=user_id, skills=skills)

    async def overview(self, from_date: date, to_date: date) -> OverviewResponse:
        from_dt = datetime.combine(from_date, time.min, tzinfo=UTC)
        to_dt = datetime.combine(to_date, time.max, tzinfo=UTC)

        total_users = await self.db.fetchval("SELECT COUNT(DISTINCT user_id) FROM sessions")

        active_users = await self.db.fetchval(
            """
            SELECT COUNT(DISTINCT s.user_id)
            FROM sessions s
            JOIN messages m ON m.session_id = s.id
            WHERE m.created_at BETWEEN $1 AND $2
            """,
            from_dt,
            to_dt,
        )

        total_sessions = await self.db.fetchval(
            "SELECT COUNT(*) FROM sessions WHERE created_at BETWEEN $1 AND $2", from_dt, to_dt
        )

        msg_row = await self.db.fetchrow(
            """
            SELECT
                COUNT(*) AS total_messages,
                COUNT(*) FILTER (WHERE role = 'assistant') AS total_assistant,
                COUNT(*) FILTER (WHERE role = 'assistant' AND grounded) AS total_grounded
            FROM messages
            WHERE created_at BETWEEN $1 AND $2
            """,
            from_dt,
            to_dt,
        )
        total_messages = msg_row["total_messages"] or 0
        total_assistant = msg_row["total_assistant"] or 0
        total_grounded = msg_row["total_grounded"] or 0

        feedback_row = await self.db.fetchrow(
            """
            SELECT COUNT(*) AS given, COUNT(*) FILTER (WHERE rating = 'up') AS ups
            FROM feedback
            WHERE created_at BETWEEN $1 AND $2
            """,
            from_dt,
            to_dt,
        )
        given = feedback_row["given"] or 0
        ups = feedback_row["ups"] or 0

        documents_uploaded = await self.db.fetchval(
            "SELECT COUNT(*) FROM documents WHERE created_at BETWEEN $1 AND $2", from_dt, to_dt
        )

        guardrail_row = await self.db.fetchrow(
            """
            SELECT COUNT(*) AS total, COUNT(*) FILTER (WHERE result = 'blocked') AS blocked
            FROM guardrail_logs
            WHERE created_at BETWEEN $1 AND $2
            """,
            from_dt,
            to_dt,
        )
        total_checks = guardrail_row["total"] or 0
        blocked_checks = guardrail_row["blocked"] or 0

        top_skills_rows = await self.db.fetch(
            """
            SELECT sc.skill_name, COUNT(DISTINCT s.id) AS session_count
            FROM sessions s
            JOIN skill_contexts sc ON sc.id = s.skill_context_id
            WHERE s.created_at BETWEEN $1 AND $2
            GROUP BY sc.skill_name
            ORDER BY session_count DESC
            LIMIT 5
            """,
            from_dt,
            to_dt,
        )

        ungrounded_rows = await self.db.fetch(
            """
            SELECT
                sc.skill_name,
                COUNT(*) FILTER (WHERE m.grounded) AS grounded_count,
                COUNT(*) AS total_count
            FROM messages m
            JOIN sessions s ON s.id = m.session_id
            JOIN skill_contexts sc ON sc.id = s.skill_context_id
            WHERE m.role = 'assistant' AND m.created_at BETWEEN $1 AND $2
            GROUP BY sc.skill_name
            ORDER BY (COUNT(*) FILTER (WHERE m.grounded))::float / COUNT(*) ASC
            LIMIT 5
            """,
            from_dt,
            to_dt,
        )

        return OverviewResponse(
            period=PeriodRange(from_=from_date, to=to_date),
            total_users=total_users or 0,
            active_users=active_users or 0,
            total_sessions=total_sessions or 0,
            total_messages=total_messages,
            avg_session_length_messages=_safe_div(total_messages, total_sessions or 0),
            grounded_response_rate=_safe_div(total_grounded, total_assistant),
            thumbs_up_rate=_safe_div(ups, given),
            documents_uploaded=documents_uploaded or 0,
            guardrail_block_rate=_safe_div(blocked_checks, total_checks),
            top_skills=[
                TopSkill(skill_name=r["skill_name"], session_count=r["session_count"])
                for r in top_skills_rows
            ],
            top_ungrounded_skills=[
                TopUngroundedSkill(
                    skill_name=r["skill_name"],
                    grounded_rate=_safe_div(r["grounded_count"], r["total_count"]),
                )
                for r in ungrounded_rows
            ],
        )
