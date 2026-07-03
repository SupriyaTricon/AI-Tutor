"""
Session memory — reads and writes conversation history directly from Postgres.

Redis was considered but dropped for the MVP. The last N turns are fetched
from the messages table on each request. This is sufficient at MVP scale.
Re-evaluate if per-message latency becomes a concern at higher user volume.
"""
import logging

import asyncpg

from app.core.config import settings

logger = logging.getLogger(__name__)


class SessionMemory:
    def __init__(self, db: asyncpg.Connection) -> None:
        self.db = db

    async def get_history(self, session_id: str) -> list[dict[str, str]]:
        """
        Return the last SESSION_MEMORY_TURNS messages for a session.

        Returns a list of {"role": str, "content": str} dicts,
        oldest first, ready to pass directly to prompt_builder.

        TODO: SELECT role, content FROM messages
              WHERE session_id = $1
              ORDER BY created_at DESC
              LIMIT $2
              then reverse to chronological order
        """
        raise NotImplementedError

    async def save_message(
        self,
        session_id: str,
        role: str,
        content: str,
        *,
        grounded: bool = True,
        guardrail_passed: bool = True,
        sources: list[dict] | None = None,
        model_version: str | None = None,
        prompt_version: str | None = None,
        skill_level_used: str | None = None,
    ) -> str:
        """
        Persist a message to the messages table and return its id.

        TODO: INSERT INTO messages (...) VALUES (...) RETURNING id
        """
        raise NotImplementedError
