"""
Optional cross-encoder reranker for improved retrieval precision.

Adds ~80ms latency. Toggle via config flag RETRIEVAL_RERANK=true.
Disabled by default for MVP.
"""
import logging

from app.modules.retrieval.schemas import RetrievedChunk

logger = logging.getLogger(__name__)


def rerank(
    query: str,
    chunks: list[RetrievedChunk],
    top_k: int = 4,
) -> list[RetrievedChunk]:
    """
    Rerank retrieved chunks using a cross-encoder for higher precision.

    TODO: load cross-encoder/ms-marco-MiniLM-L-6-v2 as a singleton
    TODO: run predict on (query, chunk.chunk_text) pairs
    TODO: sort by score descending, return top_k
    """
    raise NotImplementedError
