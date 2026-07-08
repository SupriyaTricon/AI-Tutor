import uuid

import fitz
import pytest

from app.models.team3 import DocumentStatus
from app.modules.ingestion.service import IngestionService


@pytest.mark.asyncio
async def test_create_document_record(db_conn) -> None:
    svc = IngestionService(db_conn)
    module_id = str(uuid.uuid4())

    # Insert mock module to satisfy FK/shared constraint if needed
    await db_conn.execute(
        "INSERT INTO modules (id, name) VALUES ($1, $2)", uuid.UUID(module_id), "Test Module"
    )

    doc = await svc.create_document_record(module_id, "test.pdf")

    assert doc.id is not None
    assert doc.filename == "test.pdf"
    assert doc.status == DocumentStatus.PENDING
    assert doc.module_id == module_id

    # Verify physically in DB
    row = await db_conn.fetchrow(
        "SELECT filename, status FROM documents WHERE id = $1", uuid.UUID(doc.id)
    )
    assert row is not None
    assert row["filename"] == "test.pdf"
    assert row["status"] == "pending"


@pytest.mark.asyncio
async def test_get_and_set_status(db_conn) -> None:
    svc = IngestionService(db_conn)
    module_id = str(uuid.uuid4())
    await db_conn.execute(
        "INSERT INTO modules (id, name) VALUES ($1, $2)", uuid.UUID(module_id), "Test Module"
    )

    doc = await svc.create_document_record(module_id, "test.pdf")

    # Verify set_status works
    await svc._set_status(doc.id, DocumentStatus.INDEXING)
    status_resp = await svc.get_status(doc.id)
    assert status_resp.status == "indexing"

    await svc._set_status(doc.id, DocumentStatus.READY)
    status_resp = await svc.get_status(doc.id)
    assert status_resp.status == "ready"


@pytest.mark.asyncio
async def test_run_pipeline_end_to_end(db_conn) -> None:
    svc = IngestionService(db_conn)
    module_id = str(uuid.uuid4())
    await db_conn.execute(
        "INSERT INTO modules (id, name) VALUES ($1, $2)", uuid.UUID(module_id), "Test Module"
    )

    doc = await svc.create_document_record(module_id, "test.pdf")

    # Generate a simple 1-page PDF
    pdf_doc = fitz.open()
    page = pdf_doc.new_page()
    page.insert_text((50, 50), "This is chunkable content about FastAPI and python development.")
    pdf_bytes = pdf_doc.write()
    pdf_doc.close()

    # Run the pipeline
    await svc.run_pipeline(doc.id, pdf_bytes)

    # Check document status is ready
    status_resp = await svc.get_status(doc.id)
    assert status_resp.status == "ready"

    # Check chunks were inserted
    rows = await db_conn.fetch(
        "SELECT chunk_text, chunk_index, page_number FROM document_chunks WHERE doc_id = $1",
        uuid.UUID(doc.id),
    )
    assert len(rows) > 0
    assert "FastAPI" in rows[0]["chunk_text"]
    assert rows[0]["page_number"] == 1
