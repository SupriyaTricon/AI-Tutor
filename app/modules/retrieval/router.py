"""
Retrieval router — exposes M3 RAG search as a standalone endpoint.

Useful for:
  • Testing the upload → chunk → embed → retrieve pipeline end-to-end.
  • Debugging: verify what chunks are stored for a skill before the LLM sees them.

Endpoint: GET /tutor/retrieval/search?query=...&skill_id=...&top_k=6
"""
import logging
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.modules.retrieval.service import RetrievalService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/tutor/retrieval", tags=["retrieval"])


class RetrievedChunkResponse(BaseModel):
    chunk_id: str
    doc_id: str
    section_title: str | None = None
    page_number: int | None = None
    chunk_text: str
    similarity: float


class RetrievalSearchResponse(BaseModel):
    query: str
    skill_id: str
    results: list[RetrievedChunkResponse]


@router.get("/search", response_model=RetrievalSearchResponse)
async def search_chunks(
    query: str = Query(..., description="The question or text to search for"),
    skill_id: str = Query(..., description="Scope retrieval to this skill"),
    top_k: int = Query(default=6, ge=1, le=20, description="Number of results to return"),
    user_id: UUID | None = Query(default=None, description="Caller's user_id, for logging only"),
) -> RetrievalSearchResponse:
    """
    Embed a query and return the top-k most similar chunks stored for a skill.

    Debug/internal endpoint — not part of the UI contract. Use this to verify
    the full pipeline:
    1. Upload a document  → POST /tutor/documents
    2. Search for content → GET  /tutor/retrieval/search?query=<your question>&skill_id=<id>
    """
    svc = RetrievalService()
    chunks = await svc.retrieve(query, skill_id, top_k=top_k)

    logger.info(
        "Retrieval search: user=%s skill=%s query_len=%d results=%d",
        user_id, skill_id, len(query), len(chunks),
    )

    return RetrievalSearchResponse(
        query=query,
        skill_id=skill_id,
        results=[
            RetrievedChunkResponse(
                chunk_id=c.chunk_id,
                doc_id=c.doc_id,
                section_title=c.section_title,
                page_number=c.page_number,
                chunk_text=c.chunk_text,
                similarity=c.similarity,
            )
            for c in chunks
        ],
    )
