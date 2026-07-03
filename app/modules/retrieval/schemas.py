from dataclasses import dataclass


@dataclass
class RetrievedChunk:
    chunk_id: str
    doc_id: str
    section_title: str | None
    page_number: int | None
    chunk_text: str
    similarity: float
