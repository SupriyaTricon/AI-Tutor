"""
Session router — all /tutor/* endpoints.
"""
import logging

from fastapi import APIRouter, Depends, HTTPException

from app.core.dependencies import SharedDB, Team3DB, current_user
from app.models.shared import SkillLevel, User
from app.modules.session.memory import SessionMemory
from app.modules.session.schemas import (
    CreateSessionRequest,
    CreateSessionResponse,
    FeedbackRequest,
    FeedbackResponse,
    SendMessageRequest,
    SendMessageResponse,
    SessionHistoryResponse,
    SourceReference,
)
from app.modules.session.service import TutorState, tutor_graph

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/tutor", tags=["session"])


@router.post("/sessions", status_code=201, response_model=CreateSessionResponse)
async def create_session(
    body: CreateSessionRequest,
    db: Team3DB,
    shared_db: SharedDB,
    user: User = Depends(current_user),
) -> CreateSessionResponse:
    """
    Open or resume a tutor session for a user on a skill (idempotent).

    Verifies the user has a skill details row before creating the session,
    and reuses skill_contexts populated for this user + skill. Only one
    active session per user per skill is allowed.
    """
    skill_row = await shared_db.fetchrow(
        "SELECT 1 FROM shared.user_skill_details WHERE skill_id = $1 AND user_id = $2",
        body.skill_id,
        user.user_id,
    )
    if not skill_row:
        raise HTTPException(
            status_code=404,
            detail=f"No skill details found for skill {body.skill_id}.",
        )

    context_row = await db.fetchrow(
        "SELECT id FROM skill_contexts WHERE user_id = $1 AND skill_id = $2",
        user.user_id,
        body.skill_id,
    )
    if not context_row:
        raise HTTPException(
            status_code=404,
            detail=f"Skill context for skill {body.skill_id} has not been synced yet.",
        )

    existing = await db.fetchrow(
        """
        SELECT id FROM sessions
        WHERE user_id = $1 AND skill_id = $2 AND status = 'active'
        """,
        user.user_id,
        body.skill_id,
    )
    if existing:
        return CreateSessionResponse(session_id=existing["id"])

    row = await db.fetchrow(
        """
        INSERT INTO sessions (user_id, skill_id, skill_context_id, document_id, status)
        VALUES ($1, $2, $3, $4, 'active')
        RETURNING id
        """,
        user.user_id,
        body.skill_id,
        context_row["id"],
        body.document_id,
    )
    if not row:
        raise HTTPException(status_code=500, detail="Failed to create session.")
    return CreateSessionResponse(session_id=row["id"])


@router.post(
    "/sessions/{session_id}/messages",
    response_model=SendMessageResponse,
)
async def send_message(
    session_id: int,
    body: SendMessageRequest,
    db: Team3DB,
    user: User = Depends(current_user),
) -> SendMessageResponse:
    """
    Send a message in a session and get a tutor response.

    Runs the full guard → retrieve → generate pipeline via LangGraph.
    """
    session_row = await db.fetchrow(
        """
        SELECT s.id, s.user_id, s.skill_id, s.status, sc.skill_level
        FROM sessions s
        JOIN skill_contexts sc ON sc.id = s.skill_context_id
        WHERE s.id = $1
        """,
        session_id,
    )
    if not session_row:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found.")
    if session_row["user_id"] != user.user_id:
        raise HTTPException(status_code=403, detail="You do not have access to this session.")
    if session_row["status"] != "active":
        raise HTTPException(status_code=400, detail=f"Session {session_id} is not active.")

    try:
        skill_level = SkillLevel(session_row["skill_level"])
    except ValueError:
        skill_level = SkillLevel.INTERMEDIATE

    memory = SessionMemory(db)
    history = await memory.get_history(session_id)

    initial_state: TutorState = {
        "session_id": session_id,
        "user_id": user.user_id,
        "skill_id": session_row["skill_id"],
        "query": body.message,
        "skill_level": skill_level,
        "history": history,
        "guardrail_passed": False,
        "chunks": [],
        "response": "",
        "grounded": False,
        "model_version": "",
        "prompt_version": "",
    }

    final_state: TutorState = await tutor_graph.ainvoke(
        initial_state,
        config={"configurable": {"db": db}},
    )

    await memory.save_message(
        session_id,
        "user",
        body.message,
        guardrail_passed=final_state["guardrail_passed"],
    )

    sources = [
        SourceReference(
            chunk_id=chunk.chunk_id,
            doc_id=chunk.doc_id,
            section_title=chunk.section_title,
            page_number=chunk.page_number,
        )
        for chunk in final_state["chunks"]
    ]

    await memory.save_message(
        session_id,
        "assistant",
        final_state["response"],
        grounded=final_state["grounded"],
        guardrail_passed=final_state["guardrail_passed"],
        sources=[source.model_dump() for source in sources] or None,
        model_version=final_state["model_version"] or None,
        prompt_version=final_state["prompt_version"] or None,
        skill_level_used=skill_level.value,
    )

    return SendMessageResponse(
        response=final_state["response"],
        grounded=final_state["grounded"],
        sources=sources,
    )


@router.get(
    "/sessions/{session_id}/history",
    response_model=SessionHistoryResponse,
)
async def get_session_history(
    session_id: int,
    db: Team3DB,
    user: User = Depends(current_user),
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
    session_id: int,
    message_id: int,
    body: FeedbackRequest,
    db: Team3DB,
    user: User = Depends(current_user),
) -> FeedbackResponse:
    """
    Submit thumbs up or down feedback for an assistant message.

    One rating per message; resubmitting updates the existing row.
    """
    if body.rating not in ("up", "down"):
        raise HTTPException(status_code=400, detail="rating must be 'up' or 'down'.")

    message_row = await db.fetchrow(
        """
        SELECT m.id
        FROM messages m
        JOIN sessions s ON s.id = m.session_id
        WHERE m.id = $1 AND m.session_id = $2 AND s.user_id = $3
        """,
        message_id,
        session_id,
        user.user_id,
    )
    if not message_row:
        raise HTTPException(
            status_code=404,
            detail=f"Message {message_id} not found in session {session_id}.",
        )

    await db.execute(
        """
        INSERT INTO feedback (message_id, user_id, rating, comment)
        VALUES ($1, $2, $3, $4)
        ON CONFLICT (message_id)
        DO UPDATE SET rating = EXCLUDED.rating, comment = EXCLUDED.comment
        """,
        message_id,
        user.user_id,
        body.rating,
        body.comment,
    )
    return FeedbackResponse()
