"""
Input scope guardrail — classifies queries against skill_contexts topics.
Blocks off-topic queries before they reach the knowledge base or LLM.
"""
from uuid import UUID

import asyncpg

from app.modules.guardrail.schemas import GuardrailCheckResult


class InputGuardrail:
    def __init__(self, db: asyncpg.Connection) -> None:
        self.db = db

    async def check(
        self,
        query: str,
        skill_id: UUID,
        user_id: UUID,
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

        TODO: load topics from skill_contexts by user_id + skill_id
        TODO: import embed_chunks from app.modules.ingestion.embedder
        TODO: write to guardrail_logs on block/flag
        """
        return GuardrailCheckResult(passed=True, check_type="input_scope")
