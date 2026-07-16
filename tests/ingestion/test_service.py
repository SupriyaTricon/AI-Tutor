import uuid

import fitz
import pytest

from app.models.team3 import DocumentStatus
from app.modules.ingestion.service import IngestionService


@pytest.mark.asyncio
async def test_create_document_record(db_conn) -> None:
    svc = IngestionService(db_conn)
    skill_id = uuid.uuid4()

    # Insert mock user and user_skill_details to satisfy FK/shared constraint
    user_id = uuid.uuid4()
    await db_conn.execute(
        "INSERT INTO shared.users (user_id, gmail, user_role) "
        "VALUES ($1, 'test@gmail.com', 'student')",
        user_id,
    )
    await db_conn.execute(
        "INSERT INTO shared.user_skill_details "
        "(skill_id, user_id, is_skill_path_completed) VALUES ($1, $2, 'no')",
        skill_id,
        user_id,
    )

    doc = await svc.create_document_record(skill_id, "test.pdf", uploaded_by=user_id)

    assert doc.id is not None
    assert doc.title == "test.pdf"
    assert doc.status == DocumentStatus.PENDING
    assert doc.skill_id == skill_id

    # Verify physically in DB
    row = await db_conn.fetchrow("SELECT title, status FROM documents WHERE id = $1", doc.id)
    assert row is not None
    assert row["title"] == "test.pdf"
    assert row["status"] == "pending"


@pytest.mark.asyncio
async def test_get_and_set_status(db_conn) -> None:
    svc = IngestionService(db_conn)
    skill_id = uuid.uuid4()
    user_id = uuid.uuid4()
    await db_conn.execute(
        "INSERT INTO shared.users (user_id, gmail, user_role) "
        "VALUES ($1, 'test@gmail.com', 'student')",
        user_id,
    )
    await db_conn.execute(
        "INSERT INTO shared.user_skill_details "
        "(skill_id, user_id, is_skill_path_completed) VALUES ($1, $2, 'no')",
        skill_id,
        user_id,
    )

    doc = await svc.create_document_record(skill_id, "test.pdf", uploaded_by=user_id)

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
    skill_id = uuid.uuid4()
    user_id = uuid.uuid4()
    await db_conn.execute(
        "INSERT INTO shared.users (user_id, gmail, user_role) "
        "VALUES ($1, 'test@gmail.com', 'student')",
        user_id,
    )
    await db_conn.execute(
        "INSERT INTO shared.user_skill_details "
        "(skill_id, user_id, is_skill_path_completed) VALUES ($1, $2, 'no')",
        skill_id,
        user_id,
    )

    doc = await svc.create_document_record(skill_id, "test.pdf", uploaded_by=user_id)

    # Generate a simple 1-page PDF
    pdf_doc = fitz.open()
    page = pdf_doc.new_page()
    page.insert_text((50, 50), "Hello world from our integration test document.")
    raw_bytes = pdf_doc.write()
    pdf_doc.close()

    # Run pipeline synchronously in test
    await svc.run_pipeline(doc.id, raw_bytes)

    # Check document status
    status_resp = await svc.get_status(doc.id)
    assert status_resp.status == "ready"

    # Verify chunks and embeddings exist
    chunks = await db_conn.fetch(
        "SELECT chunk_index, chunk_text, embedding FROM document_chunks WHERE document_id = $1",
        doc.id,
    )
    assert len(chunks) > 0
    assert chunks[0]["chunk_text"] == "Hello world from our integration test document."
    assert chunks[0]["embedding"] is not None
