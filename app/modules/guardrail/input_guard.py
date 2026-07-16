"""
Input scope guardrail — classifies queries against skill_contexts topics.
Blocks off-topic queries before they reach the knowledge base or LLM.
"""
import logging
from collections.abc import Sequence
from uuid import UUID

import asyncpg

from app.core.config import settings
from app.modules.ingestion.embedder import embed_chunks
from app.modules.guardrail.schemas import GuardrailCheckResult

logger = logging.getLogger(__name__)

SNIPPET_MAX_LEN = 120

class InputGuardrail:
    def __init__(self, db: asyncpg.Connection) -> None:
        self.db = db

    async def check(
        self,
        query: str,
        skill_id: UUID,
        user_id: UUID,
        session_id: int | None = None,
    ) -> GuardrailCheckResult:
        """
        Check whether a query is within the scope of the given skill.

        Steps:
            1. Load allowed_topics from local skill_contexts
            2. If no topics defined, pass through (open skill)
            3. Embed the query using the shared embedder singleton
            4. Compute max cosine similarity against embedded topics
            5. Block if similarity < GUARDRAIL_THRESHOLD
            6. Log blocked/flagged queries to guardrail_logs

        A user+skill with no configured topics is treated as an open skill
        and passes through without blocking.
        """
        allowed_topics = await self._get_allowed_topics(user_id=user_id, skill_id=skill_id)
        if not allowed_topics:
            return GuardrailCheckResult(passed=True, check_type="input_scope")

        embeddings = await embed_chunks([query, *allowed_topics])
        if len(embeddings) < 2:
            logger.warning("Input guardrail embeddings were empty, defaulting to pass")
            return GuardrailCheckResult(passed=True, check_type="input_scope")

        query_embedding = embeddings[0]
        topic_embeddings = embeddings[1:]
        max_similarity = max(_dot_similarity(query_embedding, topic_emb) for topic_emb in topic_embeddings)

        if max_similarity < settings.guardrail_threshold:
            snippet = query[:SNIPPET_MAX_LEN]
            await self._log_result(
                user_id=user_id,
                skill_id=skill_id,
                result="blocked",
                query_snippet=snippet,
                session_id=session_id,
            )
            return GuardrailCheckResult(
                passed=False,
                reason=(
                    "Query appears out of scope for this skill "
                    f"(similarity={max_similarity:.3f}, threshold={settings.guardrail_threshold:.3f})"
                ),
                check_type="input_scope",
            )

        return GuardrailCheckResult(passed=True, check_type="input_scope")

    async def _get_allowed_topics(self, user_id: UUID, skill_id: UUID) -> list[str]:
        row = await self.db.fetchrow(
            """
            SELECT allowed_topics
            FROM skill_contexts
            WHERE user_id = $1 AND skill_id = $2
            ORDER BY synced_at DESC, created_at DESC
            LIMIT 1
            """,
            user_id,
            skill_id,
        )
        if row is None:
            return []

        topics = row["allowed_topics"]
        if not isinstance(topics, Sequence) or isinstance(topics, (str, bytes)):
            return []

        return [str(topic) for topic in topics if str(topic).strip()]

    async def _log_result(
        self,
        user_id: UUID,
        skill_id: UUID,
        result: str,
        query_snippet: str,
        session_id: int | None = None,
    ) -> None:
        await self.db.execute(
            """
            INSERT INTO public.guardrail_logs (
                user_id,
                session_id,
                skill_id,
                check_type,
                result,
                query_snippet
            )
            VALUES ($1, $2, $3, 'input_scope', $4, $5)
            """,
            user_id,
            session_id,
            skill_id,
            result,
            query_snippet[:SNIPPET_MAX_LEN],
        )

def _dot_similarity(lhs: list[float], rhs: list[float]) -> float:
    return float(sum(a * b for a, b in zip(lhs, rhs, strict=False)))
