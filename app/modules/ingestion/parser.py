"""
Document parser — extracts raw text and section metadata from uploaded files.

Supported formats: PDF (.pdf), Word (.docx)
"""

import io
import logging
from typing import Any

import docx
import fitz  # PyMuPDF

from app.core.exceptions import IngestionError

logger = logging.getLogger(__name__)


def _get_active_section(page_num: int, toc: list[list[Any]]) -> str | None:
    """Find the active section title for a page from the table of contents."""
    active_title = None
    for item in toc:
        if len(item) >= 3:
            _, title, toc_page = item[0], item[1], item[2]
            if toc_page <= page_num:
                active_title = title
            else:
                break
    return active_title


def parse_document(raw_bytes: bytes) -> tuple[str, list[dict[str, Any]]]:
    """
    Parse raw file bytes into plain text and a list of page/section metadata dicts.

    Returns:
        text: full extracted text (pages/blocks separated by \f)
        metadata: list of {"page": int, "section": str | None} per page/block
    """
    # 1. Detect file type from magic bytes
    if raw_bytes.startswith(b"%PDF-"):
        file_type = "pdf"
    elif raw_bytes.startswith(b"PK\x03\x04"):
        file_type = "docx"
    else:
        raise IngestionError("Unsupported file type. Only PDF and DOCX are supported.")

    page_texts = []
    metadata = []

    # 2. Extract PDF text via PyMuPDF
    if file_type == "pdf":
        try:
            doc = fitz.open(stream=raw_bytes, filetype="pdf")
            toc = doc.get_toc()
            for page_num, page in enumerate(doc, start=1):
                text = page.get_text().strip()
                page_texts.append(text)
                section = _get_active_section(page_num, toc)
                metadata.append({"page": page_num, "section": section})
        except Exception as e:
            raise IngestionError(f"Failed to parse PDF document: {e}") from e

    # 3. Extract DOCX text via python-docx
    elif file_type == "docx":
        try:
            doc = docx.Document(io.BytesIO(raw_bytes))
            current_section_paragraphs: list[str] = []
            section_title = None
            block_index = 1

            for p in doc.paragraphs:
                p_text = p.text.strip()
                if not p_text:
                    continue

                # Detect headings as section boundary markers
                is_heading = False
                if p.style and p.style.name:
                    style_name = p.style.name.lower()
                    if "heading" in style_name or (
                        style_name.startswith("h") and style_name[1:].isdigit()
                    ):
                        is_heading = True

                if is_heading:
                    if current_section_paragraphs:
                        page_texts.append("\n\n".join(current_section_paragraphs))
                        metadata.append({"page": block_index, "section": section_title})
                        block_index += 1
                        current_section_paragraphs = []
                    section_title = p_text

                current_section_paragraphs.append(p_text)

            if current_section_paragraphs:
                page_texts.append("\n\n".join(current_section_paragraphs))
                metadata.append({"page": block_index, "section": section_title})
        except Exception as e:
            raise IngestionError(f"Failed to parse DOCX document: {e}") from e

    # 4. Empty text validation (OCR fallback placeholder)
    full_text = "\f".join(page_texts)
    if not full_text.strip():
        raise IngestionError(
            "Document contains no extractable text. Scanned PDFs are not supported."
        )

    return full_text, metadata
