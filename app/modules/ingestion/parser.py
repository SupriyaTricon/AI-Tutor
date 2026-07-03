"""
Document parser — extracts raw text and section metadata from uploaded files.

Supported formats: PDF (.pdf), Word (.docx)
"""
import logging
from typing import Any

logger = logging.getLogger(__name__)


def parse_document(raw_bytes: bytes) -> tuple[str, list[dict[str, Any]]]:
    """
    Parse raw file bytes into plain text and a list of page/section metadata dicts.

    Returns:
        text: full extracted text
        metadata: list of {"page": int, "section": str | None} per page/block

    TODO: detect file type from magic bytes (PDF: %PDF-, DOCX: PK zip header)
    TODO: implement PDF extraction via pymupdf (fitz.open)
    TODO: implement DOCX extraction via python-docx
    TODO: run OCR on image-only pages (text length == 0 after extraction)
    """
    raise NotImplementedError
