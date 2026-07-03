"""
Session router — all /tutor/* endpoints.
"""
import logging

from fastapi import APIRouter, Depends

from app.core.dependencies import Team3DB, current_employee
from app.models.shared import Employee
from app.modules.session.memory import SessionMemory
from app.modules.session.schemas import (
    CreateSessionRequest,
    CreateSessionResponse,
    FeedbackRequest,
    FeedbackResponse,
    SendMessageRequest,
    SendMessageResponse,
    SessionHistoryResponse,
)
from app.modules.session.service import tutor_graph

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/tutor", tags=["session"])


@router.post("/sessions", status_code=201, response_model=CreateSessionResponse)
async def create_session(
    body: CreateSessionRequest,
    db: Team3DB,
    employee: Employee = Depends(current_employee),
) -> CreateSessionResponse:
    """
    Open a new tutor session for an employee on a module.

    Verifies the employee is assigned to the module before creating the session.
    Only one active session per employee per module is allowed.

    TODO: check employee_modules in shared DB
    TODO: INSERT INTO sessions (...) RETURNING id
    TODO: enforce UNIQUE(employee_id, module_id) WHERE status='active'
    """
    raise NotImplementedError


@router.post(
    "/sessions/{session_id}/messages",
    response_model=SendMessageResponse,
)
async def send_message(
    session_id: str,
    body: SendMessageRequest,
    db: Team3DB,
    employee: Employee = Depends(current_employee),
) -> SendMessageResponse:
    """
    Send a message in a session and get a tutor response.

    Runs the full guard → retrieve → generate pipeline via LangGraph.

    TODO: load session from DB, verify ownership
    TODO: invoke tutor_graph with assembled TutorState
    TODO: persist user message and assistant response via SessionMemory
    """
    raise NotImplementedError


@router.get(
    "/sessions/{session_id}/history",
    response_model=SessionHistoryResponse,
)
async def get_session_history(
    session_id: str,
    db: Team3DB,
    employee: Employee = Depends(current_employee),
) -> SessionHistoryResponse:
    """Return the full message history for a session."""
    memory = SessionMemory(db)
    messages = await memory.get_history(session_id)
    return SessionHistoryResponse(
        session_id=session_id,
        messages=[{"role": m["role"], "content": m["content"]} for m in messages],
    )


@router.post(
    "/sessions/{session_id}/feedback",
    response_model=FeedbackResponse,
)
async def post_feedback(
    session_id: str,
    message_id: str,
    body: FeedbackRequest,
    db: Team3DB,
    employee: Employee = Depends(current_employee),
) -> FeedbackResponse:
    """
    Submit thumbs up or down feedback for an assistant message.

    TODO: upsert into feedback table (one rating per message, updatable)
    """
    raise NotImplementedError
