import logging
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, UploadFile

from app.core.dependencies import SharedDB, Team3DB, current_user
from app.models.shared import User
from app.modules.ingestion.schemas import DocumentStatusResponse, UploadDocumentResponse
from app.modules.ingestion.service import IngestionService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/tutor/documents", tags=["ingestion"])


@router.post("", status_code=202, response_model=UploadDocumentResponse)
async def upload_document(
    file: UploadFile,
    background_tasks: BackgroundTasks,
    db: Team3DB,
    shared_db: SharedDB,
    skill_id: UUID | None = None,
    module_id: str | None = None,
    user: User = Depends(current_user),
) -> UploadDocumentResponse:
    """
    Upload a PDF or DOCX document for a given skill (module).

    Accepts either `skill_id` (UUID) or `module_id` (the frontend name for the
    same value). The document is ingested asynchronously — poll
    /tutor/documents/{doc_id}/status to check progress.
    """
    # 1. Verify the skill exists in the shared DB
    skill_exists = await shared_db.verify_skill_exists(skill_id)
    if not skill_exists:
        raise HTTPException(status_code=400, detail=f"Skill {skill_id} does not exist.")

    # 1. Resolve the skill scope from either query param.
    raw_skill = skill_id if skill_id is not None else module_id
    if not raw_skill:
        raise HTTPException(status_code=400, detail="A skill_id (module_id) is required.")
    try:
        resolved_skill_id = raw_skill if isinstance(raw_skill, UUID) else UUID(str(raw_skill))
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="skill_id (module_id) must be a valid UUID. Select a skill first.",
        )

    # 2. Best-effort skill validation against the shared DB (never blocks upload —
    #    retrieval scoping is the real guardrail).
    if shared_db is not None:
        try:
            exists = await shared_db.fetchrow(
                "SELECT 1 FROM shared.user_skill_details WHERE skill_id = $1",
                resolved_skill_id,
            )
            if not exists:
                logger.warning("Skill %s not found in shared DB — proceeding anyway", resolved_skill_id)
        except Exception:
            logger.warning("Could not validate skill %s in shared DB — proceeding", resolved_skill_id)

    # 3. Validate file extension (PDF, DOCX only).
    filename = file.filename or "unnamed"
    if not (filename.lower().endswith(".pdf") or filename.lower().endswith(".docx")):
        raise HTTPException(
            status_code=400, detail="Unsupported file format. Only PDF and DOCX are allowed."
        )

    svc = IngestionService(db)
    doc = await svc.create_document_record(resolved_skill_id, filename)
    raw_bytes = await file.read()
    background_tasks.add_task(svc.run_pipeline, doc.id, raw_bytes)
    return UploadDocumentResponse(doc_id=doc.id)


@router.get("/{doc_id}/status", response_model=DocumentStatusResponse)
async def get_document_status(doc_id: int, db: Team3DB) -> DocumentStatusResponse:
    """Poll the ingestion status of a document."""
    svc = IngestionService(db)
    return await svc.get_status(doc_id)


@router.delete("/{doc_id}", status_code=204)
async def delete_document(
    doc_id: int,
    db: Team3DB,
    ext: str | None = None,
    user: User = Depends(current_user),
) -> None:
    """Delete a document and its chunks (document_chunks cascades on delete)."""
    if db is None:
        raise HTTPException(status_code=503, detail="Document store is not available.")
    await db.execute("DELETE FROM documents WHERE id = $1", doc_id)
