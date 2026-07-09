import uuid
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, UploadFile

from fastapi import APIRouter, BackgroundTasks, HTTPException, UploadFile

from app.core.dependencies import SharedDB, Team3DB
from app.modules.ingestion.schemas import DocumentStatusResponse, UploadDocumentResponse
from app.modules.ingestion.service import IngestionService

router = APIRouter(prefix="/tutor/documents", tags=["ingestion"])


@router.post("", status_code=202, response_model=UploadDocumentResponse)
async def upload_document(
    file: UploadFile,
    skill_id: UUID,
    background_tasks: BackgroundTasks,
    db: Team3DB,
    shared_db: SharedDB,
) -> UploadDocumentResponse:
    """
    Upload a PDF or DOCX document for a given skill.

    The document is ingested asynchronously. Poll /tutor/documents/{doc_id}/status
    to check progress.
    """
    # 1. Validate module_id is a UUID
    try:
        skill_id = uuid.UUID(skill_id)
    except ValueError as e:
        raise HTTPException(
            status_code=400, detail="Invalid skill_id format. Must be a UUID."
        ) from e

    # 2. Verify the module exists in the shared DB
    # TODO: validate from shared db
    module_row = await shared_db.fetchrow(
        "SELECT id FROM modules WHERE id = $1",
        skill_id,
    )
    if not module_row:
        raise HTTPException(status_code=400, detail=f"Module {module_id} does not exist.")

    # 3. Validate file extension (PDF, DOCX only)
    filename = file.filename or "unnamed"
    if not (filename.lower().endswith(".pdf") or filename.lower().endswith(".docx")):
        raise HTTPException(
            status_code=400, detail="Unsupported file format. Only PDF and DOCX are allowed."
        )

    svc = IngestionService(db)
    doc = await svc.create_document_record(module_id, filename)
    raw_bytes = await file.read()
    background_tasks.add_task(svc.run_pipeline, doc.id, raw_bytes)
    return UploadDocumentResponse(doc_id=doc.id)


@router.get("/{doc_id}/status", response_model=DocumentStatusResponse)
async def get_document_status(doc_id: int, db: Team3DB) -> DocumentStatusResponse:
    """Poll the ingestion status of a document."""
    svc = IngestionService(db)
    return await svc.get_status(doc_id)
