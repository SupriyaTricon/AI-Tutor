from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Form, HTTPException, Query, UploadFile

from app.core.dependencies import SharedDB, Team3DB
from app.modules.ingestion.schemas import (
    DocumentStatusResponse,
    ListDocumentsResponse,
    UploadDocumentResponse,
)
from app.modules.ingestion.service import IngestionService

router = APIRouter(prefix="/tutor/documents", tags=["ingestion"])

MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024


@router.post("", status_code=202, response_model=UploadDocumentResponse)
async def upload_document(
    file: UploadFile,
    background_tasks: BackgroundTasks,
    db: Team3DB,
    shared_db: SharedDB,
    user_id: UUID = Form(...),
    skill_id: UUID | None = Form(None),
) -> UploadDocumentResponse:
    """
    Upload a PDF or DOCX document for a given skill or globally.

    The document is ingested asynchronously. Poll /tutor/documents/{document_id}/status
    to check progress.
    """
    if skill_id is not None:
        skill_detail = await shared_db.get_user_skill_detail(user_id, skill_id)
        if not skill_detail:
            raise HTTPException(
                status_code=403, detail=f"Skill {skill_id} is not assigned to user {user_id}."
            )

    filename = file.filename or "unnamed"
    if not (filename.lower().endswith(".pdf") or filename.lower().endswith(".docx")):
        raise HTTPException(
            status_code=415, detail="Unsupported file format. Only PDF and DOCX are allowed."
        )

    raw_bytes = await file.read()
    if len(raw_bytes) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(status_code=413, detail="File exceeds the 10 MB upload limit.")

    svc = IngestionService(db)
    doc = await svc.create_document_record(skill_id, filename, uploaded_by=user_id)
    background_tasks.add_task(svc.run_pipeline, doc.id, raw_bytes)
    return UploadDocumentResponse(
        document_id=str(doc.id),
        skill_id=skill_id,
        title=doc.title,
        status="indexing",
    )


@router.get("", response_model=ListDocumentsResponse)
async def list_documents(
    db: Team3DB,
    shared_db: SharedDB,
    user_id: UUID = Query(...),
    skill_id: UUID | None = Query(None),
) -> ListDocumentsResponse:
    """List documents ingested for a skill or globally."""
    if skill_id is not None:
        skill_detail = await shared_db.get_user_skill_detail(user_id, skill_id)
        if not skill_detail:
            raise HTTPException(
                status_code=403, detail=f"Skill {skill_id} is not assigned to user {user_id}."
            )

    svc = IngestionService(db)
    return await svc.list_documents(skill_id)


@router.get("/{document_id}/status", response_model=DocumentStatusResponse)
async def get_document_status(document_id: int, db: Team3DB) -> DocumentStatusResponse:
    """Poll the ingestion status of a document."""
    svc = IngestionService(db)
    return await svc.get_status(document_id)
