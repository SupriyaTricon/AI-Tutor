import logging
from uuid import UUID

import asyncpg

from app.models.team3 import Document, DocumentStatus
from app.modules.ingestion.chunker import chunk_text
from app.modules.ingestion.embedder import embed_chunks
from app.modules.ingestion.parser import parse_document
from app.modules.ingestion.schemas import DocumentStatusResponse

logger = logging.getLogger(__name__)


class IngestionService:
    def __init__(self, db: asyncpg.Connection) -> None:
        self.db = db

    async def create_document_record(self, skill_id: UUID, filename: str) -> Document:
        """Insert a new document row with status=pending and return it."""
        # TODO: implement DB insert
        raise NotImplementedError

    async def get_status(self, doc_id: UUID) -> DocumentStatusResponse:
        """Fetch the current ingestion status for a document."""
        # TODO: query documents table by doc_id
        raise NotImplementedError

    async def run_pipeline(self, doc_id: UUID, raw_bytes: bytes) -> None:
        """
        Full ingestion pipeline — runs as a background task.

        Steps:
            1. Set status to indexing
            2. Parse raw bytes to text + metadata
            3. Chunk the text
            4. Embed each chunk
            5. Insert chunks into document_chunks
            6. Set status to ready (or failed on error)
        """
        await self._set_status(doc_id, DocumentStatus.INDEXING)
        try:
            text, metadata = parse_document(raw_bytes)
            chunks = chunk_text(text, metadata)
            embeddings = await embed_chunks([c.text for c in chunks])
            await self._insert_chunks(doc_id, chunks, embeddings)
            await self._set_status(doc_id, DocumentStatus.READY)
            logger.info("Ingestion complete for document %s (%d chunks)", doc_id, len(chunks))
        except Exception:
            await self._set_status(doc_id, DocumentStatus.FAILED)
            logger.exception("Ingestion failed for document %s", doc_id)
            raise

    async def _set_status(self, doc_id: UUID, status: DocumentStatus) -> None:
        # TODO: UPDATE documents SET status=$1 WHERE id=$2
        raise NotImplementedError

    async def _insert_chunks(
        self,
        doc_id: UUID,
        chunks: list,
        embeddings: list[list[float]],
    ) -> None:
        # TODO: batch insert into document_chunks via asyncpg executemany
        raise NotImplementedError
