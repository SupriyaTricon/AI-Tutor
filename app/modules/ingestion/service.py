import logging
from uuid import UUID

import asyncpg

from app.core.exceptions import DocumentNotFoundError, IngestionError
from app.models.team3 import Document, DocumentSource, DocumentStatus
from app.modules.ingestion.chunker import chunk_text
from app.modules.ingestion.embedder import embed_chunks
from app.modules.ingestion.parser import parse_document
from app.modules.ingestion.schemas import (
    Chunk,
    DocumentStatusResponse,
    DocumentSummary,
    ListDocumentsResponse,
)

logger = logging.getLogger(__name__)


class IngestionService:
    def __init__(self, db: asyncpg.Connection) -> None:
        self.db = db

    async def create_document_record(
        self, skill_id: UUID | None, filename: str, uploaded_by: UUID
    ) -> Document:
        """Insert a new document row with status=pending and return it."""
        row = await self.db.fetchrow(
            """
            INSERT INTO documents (skill_id, title, source, status, uploaded_by)
            VALUES ($1, $2, 'upload', 'pending', $3)
            RETURNING
                id, skill_id, title, source, storage_path, status, page_count, created_at,
                uploaded_by
            """,
            skill_id,
            filename,
            uploaded_by,
        )
        if not row:
            raise IngestionError("Failed to create document record in database.")

        return Document(
            id=row["id"],
            skill_id=row["skill_id"],
            title=row["title"],
            source=DocumentSource(row["source"]),
            storage_path=row["storage_path"],
            status=DocumentStatus(row["status"]),
            page_count=row["page_count"],
            created_at=row["created_at"],
            uploaded_by=row["uploaded_by"],
        )

    async def list_documents(self, skill_id: UUID | None = None) -> ListDocumentsResponse:
        """List documents ingested for a skill, or all documents if skill_id is None."""
        if skill_id is not None:
            rows = await self.db.fetch(
                "SELECT id, title, status, page_count, created_at FROM documents "
                "WHERE skill_id = $1 ORDER BY created_at DESC",
                skill_id,
            )
        else:
            rows = await self.db.fetch(
                "SELECT id, title, status, page_count, created_at FROM documents "
                "ORDER BY created_at DESC"
            )
        return ListDocumentsResponse(
            documents=[
                DocumentSummary(
                    document_id=str(r["id"]),
                    title=r["title"],
                    status=r["status"],
                    page_count=r["page_count"],
                    created_at=r["created_at"],
                )
                for r in rows
            ]
        )

    async def get_status(self, doc_id: int) -> DocumentStatusResponse:
        """Fetch the current ingestion status for a document."""
        row = await self.db.fetchrow(
            "SELECT id, status FROM documents WHERE id = $1",
            doc_id,
        )
        if not row:
            raise DocumentNotFoundError(f"Document with ID {doc_id} not found.")

        chunk_count = await self.db.fetchval(
            "SELECT COUNT(*) FROM document_chunks WHERE document_id = $1", doc_id
        )

        return DocumentStatusResponse(
            document_id=str(row["id"]),
            status=row["status"],
            chunk_count=chunk_count or 0,
        )

    async def run_pipeline(self, doc_id: int, raw_bytes: bytes) -> None:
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

    async def _run_pipeline_core(self, doc_id: int, raw_bytes: bytes) -> None:
        await self._set_status(doc_id, DocumentStatus.INDEXING)
        try:
            text, metadata = parse_document(raw_bytes)
            chunks = chunk_text(text, metadata)
            if not chunks:
                await self._set_status(doc_id, DocumentStatus.READY)
                logger.info("No chunks created for document %d. Marked as ready.", doc_id)
                return

            embeddings = await embed_chunks([c.text for c in chunks])
            await self._insert_chunks(doc_id, chunks, embeddings)
            await self._set_status(doc_id, DocumentStatus.READY)
            logger.info("Ingestion complete for document %d (%d chunks)", doc_id, len(chunks))
        except Exception:
            await self._set_status(doc_id, DocumentStatus.FAILED)
            logger.exception("Ingestion failed for document %d", doc_id)
            raise

    async def _set_status(self, doc_id: int, status: DocumentStatus) -> None:
        status_str = status.value if hasattr(status, "value") else status
        await self.db.execute(
            """
            UPDATE documents
            SET status = $1
            WHERE id = $2
            """,
            status_str,
            doc_id,
        )

    async def _insert_chunks(
        self,
        doc_id: int,
        chunks: list[Chunk],
        embeddings: list[list[float]],
    ) -> None:
        row = await self.db.fetchrow(
            "SELECT skill_id FROM documents WHERE id = $1",
            doc_id,
        )
        if not row:
            raise DocumentNotFoundError(f"Document with ID {doc_id} not found.")
        skill_id = row["skill_id"]

        records = []
        for i, (chunk, embedding) in enumerate(zip(chunks, embeddings, strict=True)):
            records.append(
                (
                    doc_id,
                    skill_id,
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
                document_id, skill_id, chunk_index, chunk_text,
                embedding, page_number, section_title
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7)
            """,
            records,
        )
