"""
Input scope guardrail — classifies queries against module allowed_topics.
Blocks off-topic queries before they reach the knowledge base or LLM.
"""
import logging

import asyncpg

from app.modules.guardrail.schemas import GuardrailCheckResult

logger = logging.getLogger(__name__)


class InputGuardrail:
    def __init__(self, db: asyncpg.Connection) -> None:
        self.db = db

    async def check(
        self,
        query: str,
        module_id: str,
        employee_id: str,
    ) -> GuardrailCheckResult:
        """
        Check whether a query is within the scope of the given module.

        Steps:
            1. Load allowed_topics for module_id from shared DB
            2. If no topics defined, pass through (open module)
            3. Embed the query using the shared embedder singleton
            4. Compute max cosine similarity against embedded topics
            5. Block if similarity < GUARDRAIL_THRESHOLD
            6. Log blocked/flagged queries to guardrail_logs

        TODO: load topics from shared DB
        TODO: import embed_chunks from app.modules.ingestion.embedder
        TODO: write to guardrail_logs on block/flag
        """
        raise NotImplementedError
