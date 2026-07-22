from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class UploadDocumentResponse(BaseModel):
    document_id: str
    skill_id: UUID | None = None
    title: str
    status: str = "indexing"


class DocumentStatusResponse(BaseModel):
    document_id: str
    status: str  # pending | indexing | ready | failed
    chunk_count: int = 0


class DocumentSummary(BaseModel):
    document_id: str
    title: str
    status: str
    page_count: int | None = None
    created_at: datetime


class ListDocumentsResponse(BaseModel):
    documents: list[DocumentSummary]


class ChunkMetadata(BaseModel):
    section_title: str | None = None
    page_number: int | None = None
    chunk_index: int = 0


class Chunk(BaseModel):
    text: str = Field(..., min_length=1)
    metadata: ChunkMetadata = Field(default_factory=ChunkMetadata)
