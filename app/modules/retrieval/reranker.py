"""
Optional cross-encoder reranker for improved retrieval precision.

Adds ~80ms latency. Toggle via config flag RETRIEVAL_RERANK=true.
Disabled by default for MVP.
"""
import logging

from sentence_transformers import CrossEncoder

from app.modules.retrieval.schemas import RetrievedChunk

logger = logging.getLogger(__name__)

# Loaded lazily — only instantiated when reranking is actually used.
_cross_encoder: CrossEncoder | None = None


def _get_cross_encoder() -> CrossEncoder:
    global _cross_encoder
    if _cross_encoder is None:
        _cross_encoder = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")
    return _cross_encoder


def rerank(
    query: str,
    chunks: list[RetrievedChunk],
    top_k: int = 4,
) -> list[RetrievedChunk]:
    """
    Rerank retrieved chunks using a cross-encoder for higher precision.

    Args:
        query: the original user question
        chunks: candidate chunks from the initial vector search
        top_k: number of chunks to return after reranking

    Returns:
        top_k chunks ordered by cross-encoder relevance score (descending)
    """
    if not chunks:
        return chunks

    model = _get_cross_encoder()
    pairs = [(query, chunk.chunk_text) for chunk in chunks]
    scores: list[float] = model.predict(pairs).tolist()

    reranked = sorted(zip(chunks, scores), key=lambda x: x[1], reverse=True)
    return [chunk for chunk, _ in reranked[:top_k]]
