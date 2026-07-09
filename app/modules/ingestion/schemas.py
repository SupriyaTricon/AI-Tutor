from uuid import UUID

from pydantic import BaseModel, Field


class UploadDocumentResponse(BaseModel):
    doc_id: UUID
    status: str = "indexing"


class DocumentStatusResponse(BaseModel):
    doc_id: UUID
    status: str  # pending | indexing | ready | failed


class ChunkMetadata(BaseModel):
    section_title: str | None = None
    page_number: int | None = None
    chunk_index: int = 0


class Chunk(BaseModel):
    text: str = Field(..., min_length=1)
    metadata: ChunkMetadata = Field(default_factory=ChunkMetadata)
