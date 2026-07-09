from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, UploadFile

from app.core.dependencies import Team3DB
from app.modules.ingestion.schemas import DocumentStatusResponse, UploadDocumentResponse
from app.modules.ingestion.service import IngestionService

router = APIRouter(prefix="/tutor/documents", tags=["ingestion"])


@router.post("", status_code=202, response_model=UploadDocumentResponse)
async def upload_document(
    file: UploadFile,
    skill_id: UUID,
    background_tasks: BackgroundTasks,
    db: Team3DB,
) -> UploadDocumentResponse:
    """
    Upload a PDF or DOCX document for a given skill.

    The document is ingested asynchronously. Poll /tutor/documents/{doc_id}/status
    to check progress.
    """
    # TODO: verify the skill exists in the shared DB
    # TODO: validate file type (PDF, DOCX only)
    svc = IngestionService(db)
    doc = await svc.create_document_record(skill_id, file.filename or "unnamed")
    raw_bytes = await file.read()
    background_tasks.add_task(svc.run_pipeline, doc.id, raw_bytes)
    return UploadDocumentResponse(doc_id=doc.id)


@router.get("/{doc_id}/status", response_model=DocumentStatusResponse)
async def get_document_status(doc_id: UUID, db: Team3DB) -> DocumentStatusResponse:
    """Poll the ingestion status of a document."""
    svc = IngestionService(db)
    return await svc.get_status(doc_id)
