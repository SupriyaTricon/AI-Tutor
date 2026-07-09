from dataclasses import dataclass
from uuid import UUID


@dataclass
class RetrievedChunk:
    chunk_id: UUID
    doc_id: UUID
    section_title: str | None
    page_number: int | None
    chunk_text: str
    similarity: float
