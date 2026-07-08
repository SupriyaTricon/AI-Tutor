import io

import docx
import fitz
import pytest

from app.core.exceptions import IngestionError
from app.modules.ingestion.parser import parse_document


class TestParser:
    def test_parse_pdf_success(self) -> None:
        # Create a simple PDF in memory
        doc = fitz.open()
        page = doc.new_page()
        page.insert_text((50, 50), "Hello this is page one content.")

        # Set a table of contents (TOC)
        # format: [level, title, page_number]
        doc.set_toc([[1, "Intro Section", 1]])

        pdf_bytes = doc.write()
        doc.close()

        text, metadata = parse_document(pdf_bytes)

        assert "Hello this is page one content." in text
        assert len(metadata) == 1
        assert metadata[0]["page"] == 1
        assert metadata[0]["section"] == "Intro Section"

    def test_parse_docx_success(self) -> None:
        # Create a simple DOCX in memory
        doc = docx.Document()
        doc.add_heading("Section A", level=1)
        doc.add_paragraph("Paragraph inside Section A.")
        doc.add_heading("Section B", level=1)
        doc.add_paragraph("Paragraph inside Section B.")

        docx_buffer = io.BytesIO()
        doc.save(docx_buffer)
        docx_bytes = docx_buffer.getvalue()

        text, metadata = parse_document(docx_bytes)

        # We split headings/sections into separate blocks via \f
        parts = text.split("\f")
        assert len(parts) == 2
        assert "Section A" in parts[0]
        assert "Paragraph inside Section A." in parts[0]
        assert "Section B" in parts[1]
        assert "Paragraph inside Section B." in parts[1]

        assert len(metadata) == 2
        assert metadata[0]["page"] == 1
        assert metadata[0]["section"] == "Section A"
        assert metadata[1]["page"] == 2
        assert metadata[1]["section"] == "Section B"

    def test_unsupported_file_format(self) -> None:
        bad_bytes = b"random header text that is not a pdf or zip zip zip"
        with pytest.raises(IngestionError, match="Unsupported file type"):
            parse_document(bad_bytes)

    def test_empty_pdf_raises_error(self) -> None:
        # PDF with no text content
        doc = fitz.open()
        doc.new_page()  # empty page
        pdf_bytes = doc.write()
        doc.close()

        with pytest.raises(IngestionError, match="Document contains no extractable text"):
            parse_document(pdf_bytes)
