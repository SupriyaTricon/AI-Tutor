import logging
import uuid

import asyncpg

from app.core.exceptions import DocumentNotFoundError, IngestionError
from app.models.team3 import Document, DocumentStatus
from app.modules.ingestion.chunker import chunk_text
from app.modules.ingestion.embedder import embed_chunks
from app.modules.ingestion.parser import parse_document
from app.modules.ingestion.schemas import Chunk, DocumentStatusResponse

logger = logging.getLogger(__name__)


class IngestionService:
    def __init__(self, db: asyncpg.Connection) -> None:
        self.db = db

    async def create_document_record(self, module_id: str, filename: str) -> Document:
        """Insert a new document row with status=pending and return it."""
        try:
            module_uuid = uuid.UUID(module_id)
        except ValueError as e:
            raise IngestionError(f"Invalid module ID format: {module_id}") from e

        row = await self.db.fetchrow(
            """
            INSERT INTO documents (module_id, filename, status)
            VALUES ($1, $2, 'pending')
            RETURNING id, module_id, filename, status, created_at, updated_at
            """,
            module_uuid,
            filename,
        )
        if not row:
            raise IngestionError("Failed to create document record in database.")

        return Document(
            id=str(row["id"]),
            module_id=str(row["module_id"]),
            filename=row["filename"],
            status=DocumentStatus(row["status"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    async def get_status(self, doc_id: str) -> DocumentStatusResponse:
        """Fetch the current ingestion status for a document."""
        try:
            doc_uuid = uuid.UUID(doc_id)
        except ValueError as e:
            raise DocumentNotFoundError(f"Document with ID {doc_id} not found.") from e

        row = await self.db.fetchrow(
            "SELECT id, status FROM documents WHERE id = $1",
            doc_uuid,
        )
        if not row:
            raise DocumentNotFoundError(f"Document with ID {doc_id} not found.")

        return DocumentStatusResponse(
            doc_id=str(row["id"]),
            status=row["status"],
        )

    async def run_pipeline(self, doc_id: str, raw_bytes: bytes) -> None:
        """
        Full ingestion pipeline — runs as a background task.

        Acquires its own connection from the pool if available,
        otherwise reuses self.db (for unit test isolation).
        """
        from app.core.database import _team3_pool, team3_db_context

        if _team3_pool is not None:
            async with team3_db_context() as conn:
                self.db = conn
                await self._run_pipeline_core(doc_id, raw_bytes)
        else:
            # In test environment, reuse self.db connection which is transactional
            await self._run_pipeline_core(doc_id, raw_bytes)

    async def _run_pipeline_core(self, doc_id: str, raw_bytes: bytes) -> None:
        await self._set_status(doc_id, DocumentStatus.INDEXING)
        try:
            text, metadata = parse_document(raw_bytes)
            chunks = chunk_text(text, metadata)
            if not chunks:
                await self._set_status(doc_id, DocumentStatus.READY)
                logger.info("No chunks created for document %s. Marked as ready.", doc_id)
                return

            embeddings = await embed_chunks([c.text for c in chunks])
            await self._insert_chunks(doc_id, chunks, embeddings)
            await self._set_status(doc_id, DocumentStatus.READY)
            logger.info("Ingestion complete for document %s (%d chunks)", doc_id, len(chunks))
        except Exception:
            await self._set_status(doc_id, DocumentStatus.FAILED)
            logger.exception("Ingestion failed for document %s", doc_id)
            raise

    async def _set_status(self, doc_id: str, status: DocumentStatus) -> None:
        try:
            doc_uuid = uuid.UUID(doc_id)
        except ValueError:
            return

        status_str = status.value if hasattr(status, "value") else status
        await self.db.execute(
            """
            UPDATE documents
            SET status = $1, updated_at = NOW()
            WHERE id = $2
            """,
            status_str,
            doc_uuid,
        )

    async def _insert_chunks(
        self,
        doc_id: str,
        chunks: list[Chunk],
        embeddings: list[list[float]],
    ) -> None:
        try:
            doc_uuid = uuid.UUID(doc_id)
        except ValueError as e:
            raise DocumentNotFoundError(f"Invalid document ID: {doc_id}") from e

        row = await self.db.fetchrow(
            "SELECT module_id FROM documents WHERE id = $1",
            doc_uuid,
        )
        if not row:
            raise DocumentNotFoundError(f"Document with ID {doc_id} not found.")
        module_id = row["module_id"]

        records = []
        for i, (chunk, embedding) in enumerate(zip(chunks, embeddings, strict=True)):
            records.append(
                (
                    doc_uuid,
                    module_id,
                    chunk.metadata.chunk_index if chunk.metadata.chunk_index is not None else i,
                    chunk.text,
                    str(
                        embedding
                    ),  # Format list of floats as '[x, y, ...]' string for pgvector implicit cast
                    chunk.metadata.page_number,
                    chunk.metadata.section_title,
                )
            )

        await self.db.executemany(
            """
            INSERT INTO document_chunks (
                doc_id, module_id, chunk_index, chunk_text, embedding, page_number, section_title
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7)
            """,
            records,
        )
