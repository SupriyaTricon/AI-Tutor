"""
RAG retrieval — pgvector cosine similarity search over `document_chunks`,
always scoped to a module (skill).

Flow:
  1. Embed the query with the same model as ingestion (bge-small-en-v1.5).
  2. Run a pgvector cosine similarity search on `document_chunks`.
  3. Restrict the search to the given module_id (skill_id) — the retrieval guardrail.
  4. Take the top-k matches (default 6).
  5. Optionally rerank with a cross-encoder (RETRIEVAL_RERANK).
  6. Return the ranked RetrievedChunk list.

The WHERE skill_id = $2 clause is mandatory — it is the retrieval guardrail and
must never be optional or removed.
"""
import logging

import numpy as np

from app.core.config import settings
from app.core.database import get_team3_pool
from app.modules.ingestion.embedder import embed_chunks
from app.modules.retrieval.schemas import RetrievedChunk

logger = logging.getLogger(__name__)

DEFAULT_TOP_K = 6


class RetrievalService:
    """
    Retrieves the top-k most relevant chunks for a query within a module.

    Pass db= explicitly (FastAPI DI endpoints) or leave it None to let the
    service acquire a connection automatically from the global Team 3 pool
    (used by LangGraph nodes which run outside FastAPI's DI context).
    """

    def __init__(self, db=None) -> None:
        self.db = db  # optional pre-acquired asyncpg connection

    async def retrieve(
        self,
        query: str,
        module_id: str,
        top_k: int = DEFAULT_TOP_K,
    ) -> list[RetrievedChunk]:
        """
        Embed the query and return the top-k most similar chunks for the module.

        When RETRIEVAL_RERANK is enabled a wider candidate pool is fetched and a
        cross-encoder re-orders it down to top_k.

        The WHERE skill_id = $2 clause is mandatory — never remove it.
        """
        if not module_id:
            return []

        # 1. Convert the query into an embedding (same model as ingestion).
        query_vectors = await embed_chunks([query])
        query_vector = query_vectors[0]

        # 4/5. With reranking on, fetch a wider candidate pool first.
        fetch_k = top_k
        if settings.retrieval_rerank:
            fetch_k = max(top_k, settings.retrieval_rerank_candidates)

        # 2/3. pgvector cosine search on document_chunks, scoped to module_id.
        if self.db is not None:
            chunks = await self._retrieve_pgvector(self.db, query_vector, module_id, fetch_k)
        else:
            pool = get_team3_pool()
            if pool is None:
                logger.warning(
                    "Team 3 DB pool unavailable — no chunks retrieved for module=%s", module_id
                )
                return []
            async with pool.acquire() as conn:
                chunks = await self._retrieve_pgvector(conn, query_vector, module_id, fetch_k)

        logger.info(
            "Retrieved %d chunks module=%s query_len=%d", len(chunks), module_id, len(query)
        )

        # 5. Optionally rerank the candidates down to top_k.
        if settings.retrieval_rerank and chunks:
            from app.modules.retrieval.reranker import rerank

            chunks = rerank(query, chunks, top_k=top_k)
            logger.info("Reranked to %d chunks module=%s", len(chunks), module_id)

        # 6. Return the ranked chunk list.
        return chunks

    @staticmethod
    async def _retrieve_pgvector(
        conn,
        query_vector: list[float],
        module_id: str,
        top_k: int,
    ) -> list[RetrievedChunk]:
        """pgvector HNSW cosine similarity search over the `document_chunks` table.

        Columns used:
          skill_id    — retrieval guardrail (= module_id in the app layer)
          document_id — FK to the documents table
          chunk_index — used together with document_id to build a unique chunk_id
        """
        import pgvector.asyncpg as pv_asyncpg

        _SQL = """
        SELECT
            document_id::text               AS document_id,
            chunk_index,
            section_title,
            page_number,
            chunk_text,
            1 - (embedding <=> $1::vector)  AS similarity
        FROM document_chunks
        WHERE skill_id::text = $2
        ORDER BY embedding <=> $1::vector
        LIMIT $3
        """
        await pv_asyncpg.register_vector(conn)
        qv = np.array(query_vector, dtype=np.float32)
        rows = await conn.fetch(_SQL, qv, module_id, top_k)
        return [
            RetrievedChunk(
                chunk_id=f"{row['document_id']}:{row['chunk_index']}",
                doc_id=row["document_id"],
                section_title=row["section_title"],
                page_number=row["page_number"],
                chunk_text=row["chunk_text"],
                similarity=float(row["similarity"]),
            )
            for row in rows
        ]
