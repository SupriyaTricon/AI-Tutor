"""
RAG retrieval — pgvector HNSW similarity search, always scoped to a module.

The retrieval query enforces module_id scoping at the SQL level.
This is the retrieval guardrail — it is not possible to retrieve chunks
from a module the employee is not currently working in.
"""
import logging

import asyncpg

from app.modules.retrieval.schemas import RetrievedChunk

logger = logging.getLogger(__name__)

DEFAULT_TOP_K = 6


class RetrievalService:
    def __init__(self, db: asyncpg.Connection) -> None:
        self.db = db

    async def retrieve(
        self,
        query: str,
        module_id: str,
        top_k: int = DEFAULT_TOP_K,
    ) -> list[RetrievedChunk]:
        """
        Embed the query and return the top-k most similar chunks for the module.

        The WHERE module_id = $2 clause is mandatory — never remove it.

        TODO: call embed_chunks([query]) from ingestion.embedder
        TODO: run pgvector cosine similarity query with module_id filter
        TODO: return list of RetrievedChunk
        """
        raise NotImplementedError
