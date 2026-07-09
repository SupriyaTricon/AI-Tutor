from dataclasses import dataclass

@dataclass
class RetrievedChunk:
    chunk_id: int
    doc_id: int
    section_title: str | None
    page_number: int | None
    chunk_text: str
    similarity: float
