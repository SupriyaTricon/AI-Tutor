"""
Session memory — reads and writes conversation history directly from Postgres.

Redis was considered but dropped for the MVP. The last N turns are fetched
from the messages table on each request. This is sufficient at MVP scale.
Re-evaluate if per-message latency becomes a concern at higher user volume.
"""
import json
import logging
from datetime import datetime

import asyncpg

from app.core.config import settings

logger = logging.getLogger(__name__)

# Caps total history size sent to the LLM regardless of SESSION_MEMORY_TURNS.
# Verbose replies (long markdown answers) can otherwise make the prompt grow
# unbounded turn over turn — a longer prompt makes reasoning-capable models
# spend more of their completion budget "thinking", which increases the risk
# of truncation before a visible answer is produced (see
# OpenAICompatibleAdapter.generate).
HISTORY_CHAR_BUDGET = 6000


class SessionMemory:
    def __init__(self, db: asyncpg.Connection) -> None:
        self.db = db

    async def get_history(self, session_id: int) -> list[dict[str, str]]:
        """
        Return up to the last SESSION_MEMORY_TURNS messages for a session,
        further trimmed to HISTORY_CHAR_BUDGET total characters (always
        keeping at least the single most recent turn).

        Returns a list of {"role": str, "content": str} dicts,
        oldest first, ready to pass directly to prompt_builder.
        """
        rows = await self.db.fetch(
            """
            SELECT role, content
            FROM messages
            WHERE session_id = $1
            ORDER BY created_at DESC, id DESC
            LIMIT $2
            """,
            session_id,
            settings.session_memory_turns,
        )

        trimmed: list[dict[str, str]] = []
        total_chars = 0
        for row in rows:  # most-recent-first
            turn = {"role": row["role"], "content": row["content"]}
            projected = total_chars + len(turn["content"])
            if trimmed and projected > HISTORY_CHAR_BUDGET:
                break
            trimmed.append(turn)
            total_chars = projected

        return list(reversed(trimmed))

    async def save_message(
        self,
        session_id: int,
        role: str,
        content: str,
        *,
        grounded: bool = True,
        guardrail_passed: bool = True,
        sources: list[dict] | None = None,
        model_version: str | None = None,
        prompt_version: str | None = None,
        skill_level_used: str | None = None,
    ) -> tuple[int, datetime]:
        """Persist a message to the messages table and return (id, created_at)."""
        row = await self.db.fetchrow(
            """
            INSERT INTO messages (
                session_id, role, content, grounded, guardrail_passed,
                sources, model_version, prompt_version, skill_level_used
            )
            VALUES ($1, $2, $3, $4, $5, $6::jsonb, $7, $8, $9)
            RETURNING id, created_at
            """,
            session_id,
            role,
            content,
            grounded,
            guardrail_passed,
            json.dumps(sources) if sources is not None else None,
            model_version,
            prompt_version,
            skill_level_used,
        )
        if not row:
            raise RuntimeError(f"Failed to insert message for session {session_id}.")
        return int(row["id"]), row["created_at"]
