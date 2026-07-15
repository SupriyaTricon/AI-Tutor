"""
Retrieval router — exposes M3 RAG search as a standalone endpoint.

Useful for:
  • Testing the upload → chunk → embed → retrieve pipeline end-to-end.
  • Debugging: verify what chunks are stored for a module before the LLM sees them.

Endpoint: GET /tutor/retrieval/search?query=...&module_id=...&top_k=6
"""
import logging

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.core.dependencies import current_user
from app.models.shared import User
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
    module_id: str
    results: list[RetrievedChunkResponse]


@router.get("/search", response_model=RetrievalSearchResponse)
async def search_chunks(
    query: str = Query(..., description="The question or text to search for"),
    module_id: str = Query(..., description="Scope retrieval to this module"),
    top_k: int = Query(default=6, ge=1, le=20, description="Number of results to return"),
    user: User = Depends(current_user),
) -> RetrievalSearchResponse:
    """
    Embed a query and return the top-k most similar chunks stored for a module.

    Use this to verify the full pipeline:
    1. Upload a document  → POST /tutor/documents?module_id=<id>
    2. Search for content → GET  /tutor/retrieval/search?query=<your question>&module_id=<id>
    """
    svc = RetrievalService()
    chunks = await svc.retrieve(query, module_id, top_k=top_k)

    logger.info(
        "Retrieval search: user=%s module=%s query_len=%d results=%d",
        user.user_id, module_id, len(query), len(chunks),
    )

    return RetrievalSearchResponse(
        query=query,
        module_id=module_id,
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
