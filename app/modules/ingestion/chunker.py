"""
Text chunker — splits extracted document text into overlapping chunks.

Target chunk size: 300-800 tokens with overlap to preserve context across boundaries.
"""
import logging
from typing import Any

from app.modules.ingestion.schemas import Chunk, ChunkMetadata

logger = logging.getLogger(__name__)

CHUNK_SIZE = 500        # target tokens per chunk
CHUNK_OVERLAP = 50      # overlap tokens between adjacent chunks


def chunk_text(text: str, page_metadata: list[dict[str, Any]]) -> list[Chunk]:
    """
    Split text into overlapping chunks, preserving section and page metadata.

    Args:
        text: full extracted document text
        page_metadata: list of metadata dicts from parser (page, section)

    Returns:
        list of Chunk objects ready for embedding

    TODO: use langchain_text_splitters.RecursiveCharacterTextSplitter
    TODO: map page/section metadata back onto each resulting chunk
    TODO: strip boilerplate (page numbers, headers/footers)
    """
    raise NotImplementedError
