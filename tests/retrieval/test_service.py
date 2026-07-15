"""
Tests for the RAG retrieval service (M3).

The service searches `document_chunks` via pgvector. These tests mock the
asyncpg connection to validate the SQL column names, the module_id (skill_id)
scoping guardrail, and the shape of the returned RetrievedChunk objects.
"""
from unittest.mock import AsyncMock, MagicMock, patch

import numpy as np

from app.modules.retrieval.schemas import RetrievedChunk
from app.modules.retrieval.service import RetrievalService

_EMBED = "app.modules.retrieval.service.embed_chunks"
_POOL = "app.modules.retrieval.service.get_team3_pool"
_REGISTER = "pgvector.asyncpg.register_vector"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_embedding(seed: int = 0) -> list[float]:
    """Return a normalised 384-dim vector (same dim as bge-small-en-v1.5)."""
    rng = np.random.default_rng(seed)
    v = rng.random(384).astype(np.float32)
    return (v / np.linalg.norm(v)).tolist()


def _fake_db_row(document_id: str, chunk_index: int, similarity: float = 0.85) -> dict:
    """Dict that mimics an asyncpg Record matching the Supabase document_chunks schema."""
    return {
        "document_id": document_id,
        "chunk_index": chunk_index,
        "section_title": "Introduction",
        "page_number": 1,
        "chunk_text": f"Sample chunk text for doc={document_id} idx={chunk_index}",
        "similarity": similarity,
    }


# ---------------------------------------------------------------------------
# pgvector SQL tests — mock asyncpg connection; validates DB column names
# ---------------------------------------------------------------------------

class TestRetrievalPgvector:
    """
    Validate the pgvector SQL path using a mocked asyncpg connection.
    These tests verify the correct Supabase schema column names are used.
    """

    def _mock_pool(self, rows: list[dict]) -> MagicMock:
        """Build a mock pool whose acquire() context manager yields a connection."""
        conn = AsyncMock()
        conn.fetch.return_value = rows

        pool = MagicMock()
        pool.acquire.return_value.__aenter__ = AsyncMock(return_value=conn)
        pool.acquire.return_value.__aexit__ = AsyncMock(return_value=False)
        return pool, conn

    async def test_returns_chunks_from_db(self) -> None:
        rows = [_fake_db_row("doc-a", i, similarity=0.9 - i * 0.05) for i in range(6)]
        pool, conn = self._mock_pool(rows)

        with patch(_EMBED, new=AsyncMock(return_value=[_make_embedding()])), \
             patch(_POOL, return_value=pool), \
             patch(_REGISTER, new=AsyncMock()):
            svc = RetrievalService()
            results = await svc.retrieve("what is a function", module_id="skill-123", top_k=6)

        assert len(results) == 6
        assert all(isinstance(c, RetrievedChunk) for c in results)

    async def test_skill_id_passed_as_second_sql_param(self) -> None:
        """skill_id must be $2 in the SQL — this is the retrieval guardrail."""
        pool, conn = self._mock_pool([_fake_db_row("doc-b", 0)])

        with patch(_EMBED, new=AsyncMock(return_value=[_make_embedding()])), \
             patch(_POOL, return_value=pool), \
             patch(_REGISTER, new=AsyncMock()):
            svc = RetrievalService()
            await svc.retrieve("query", module_id="my-skill-id", top_k=3)

        call_args = conn.fetch.call_args
        assert call_args.args[2] == "my-skill-id", "skill_id must be $2 in SQL query"

    async def test_chunk_id_built_from_document_id_and_chunk_index(self) -> None:
        """chunk_id = '{document_id}:{chunk_index}' — validates schema column names."""
        rows = [_fake_db_row("doc-uuid-123", 5, similarity=0.88)]
        pool, _ = self._mock_pool(rows)

        with patch(_EMBED, new=AsyncMock(return_value=[_make_embedding()])), \
             patch(_POOL, return_value=pool), \
             patch(_REGISTER, new=AsyncMock()):
            svc = RetrievalService()
            results = await svc.retrieve("query", module_id="skill-x", top_k=1)

        assert results[0].chunk_id == "doc-uuid-123:5"
        assert results[0].doc_id == "doc-uuid-123"

    async def test_empty_module_id_returns_empty_list(self) -> None:
        """An empty module_id must short-circuit to [] (no query, no leakage)."""
        with patch(_EMBED, new=AsyncMock(return_value=[_make_embedding()])):
            svc = RetrievalService()
            results = await svc.retrieve("query", module_id="", top_k=6)

        assert results == []

    async def test_returns_empty_when_pool_unavailable(self) -> None:
        """With no DB pool configured, retrieval returns [] (grounded=False upstream)."""
        with patch(_EMBED, new=AsyncMock(return_value=[_make_embedding()])), \
             patch(_POOL, return_value=None):
            svc = RetrievalService()
            results = await svc.retrieve("query", module_id="skill-x", top_k=6)

        assert results == []

