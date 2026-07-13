"""
Text chunker — splits extracted document text into overlapping chunks.

Target chunk size: 300-800 tokens with overlap to preserve context across boundaries.
"""

import logging
from typing import Any

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.modules.ingestion.schemas import Chunk, ChunkMetadata

logger = logging.getLogger(__name__)


CHUNK_SIZE = 500  # target tokens per chunk
CHUNK_OVERLAP = 50  # overlap tokens between adjacent chunks


def chunk_text(text: str, page_metadata: list[dict[str, Any]]) -> list[Chunk]:
    """
    Split text into overlapping chunks, preserving section and page metadata.

    Args:
        text: full extracted document text (pages/blocks separated by \f)
        page_metadata: list of metadata dicts from parser (page, section)

    Returns:
        list of Chunk objects ready for embedding
    """
    if not text.strip():
        return []

    # Split the document text back into its pages/blocks
    pages = text.split("\f")
    if len(pages) != len(page_metadata):
        logger.warning(
            "Mismatch between split pages count (%d) and page metadata count (%d)",
            len(pages),
            len(page_metadata),
        )

    # Use a word-count proxy for tokens
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        length_function=lambda x: len(x.split()),
        separators=["\n\n", "\n", " ", ""],
    )

    chunks: list[Chunk] = []
    global_chunk_idx = 0

    for page_idx, page_text in enumerate(pages):
        # Fallback to empty dict if index is out of bounds
        meta = page_metadata[page_idx] if page_idx < len(page_metadata) else {}
        page_number = meta.get("page")
        section_title = meta.get("section")

        # Split page text into sub-chunks
        page_chunks = splitter.split_text(page_text)

        for sub_chunk_text in page_chunks:
            sub_chunk_text = sub_chunk_text.strip()
            if not sub_chunk_text:
                continue

            chunk_meta = ChunkMetadata(
                section_title=section_title, page_number=page_number, chunk_index=global_chunk_idx
            )
            chunks.append(Chunk(text=sub_chunk_text, metadata=chunk_meta))
            global_chunk_idx += 1

    return chunks
