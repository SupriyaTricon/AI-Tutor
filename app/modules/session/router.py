"""
Session router — all /tutor/* endpoints.
"""
import itertools
import logging

from fastapi import APIRouter, Depends

from app.core.config import settings
from app.core.dependencies import Team3DB, current_user
from app.models.shared import SkillLevel, User
from app.modules.llm.factory import get_llm, llm_configured
from app.modules.llm.prompt_builder import build_messages
from app.modules.llm.schemas import ChatMessage
from app.modules.retrieval.schemas import RetrievedChunk
from app.modules.retrieval.service import RetrievalService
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

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/tutor", tags=["session"])

# In-memory session registry — lets the chat flow work without a database.
# Maps session_id → {"user_id": str, "module_id": str}.
_session_counter = itertools.count(1)
_sessions: dict[int, dict[str, str]] = {}

_RETRIEVAL_TOP_K = 6


@router.post("/sessions", status_code=201, response_model=CreateSessionResponse)
async def create_session(
    body: CreateSessionRequest,
    db: Team3DB,
    user: User = Depends(current_user),
) -> CreateSessionResponse:
    """
    Open a new tutor session for a user on a module (skill).

    Works with or without a database — the session is tracked in memory so the
    chat pipeline can run immediately for local/UI testing.
    """
    module_id = body.module_id or (str(body.skill_id) if body.skill_id else "general")
    session_id = next(_session_counter)
    _sessions[session_id] = {"user_id": str(user.user_id), "module_id": module_id}

    logger.info("Created session %d user=%s module=%s", session_id, user.user_id, module_id)
    return CreateSessionResponse(session_id=session_id)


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

    Runs retrieval scoped to the session's module, then generates an answer
    with the configured LLM. If no LLM is configured, returns a grounded
    fallback built from the retrieved material so the flow stays testable.
    """
    session = _sessions.get(session_id)
    module_id = session["module_id"] if session else "general"

    # 1. Retrieve relevant chunks for the module (resilient: never raises).
    chunks: list[RetrievedChunk] = []
    try:
        chunks = await RetrievalService().retrieve(
            body.message, module_id, top_k=_RETRIEVAL_TOP_K
        )
    except Exception:
        logger.exception("Retrieval failed for session=%s module=%s", session_id, module_id)

    # 2. Include any document text the frontend passed inline as extra context.
    if body.doc_context:
        chunks = [
            RetrievedChunk(
                chunk_id="uploaded",
                doc_id="uploaded",
                section_title="Uploaded document",
                page_number=None,
                chunk_text=body.doc_context,
                similarity=1.0,
            ),
            *chunks,
        ]

    # 3. Keep only chunks similar enough to actually ground the answer.
    #    If nothing clears the bar, fall back to the LLM's general knowledge.
    threshold = settings.retrieval_grounding_threshold
    relevant = [c for c in chunks if c.similarity >= threshold]
    grounded = len(relevant) > 0
    history = [{"role": h.role, "content": h.content} for h in body.history]

    # 4. Generate: grounded on material, or from the LLM's general knowledge.
    response_text = await _generate_answer(body.message, history, relevant, grounded)

    sources = [
        SourceReference(
            chunk_id=c.chunk_id,
            doc_id=c.doc_id,
            section_title=c.section_title,
            page_number=c.page_number,
        )
        for c in relevant
        if c.chunk_id != "uploaded"
    ]

    top_sim = max((c.similarity for c in chunks), default=0.0)
    logger.info(
        "Message session=%s user=%s module=%s grounded=%s relevant=%d/%d top_sim=%.3f",
        session_id, user.user_id, module_id, grounded, len(relevant), len(chunks), top_sim,
    )
    return SendMessageResponse(response=response_text, grounded=grounded, sources=sources)


GENERAL_SYSTEM_PROMPT = (
    "You are an AI tutor helping an employee learn. No specific course material "
    "matched this question, so answer accurately from your own knowledge. Be clear "
    "and concise, use short examples where helpful, and keep the explanation focused "
    "on helping the employee learn."
)


def _general_messages(query: str, history: list[dict[str, str]]) -> list[ChatMessage]:
    """Build a general-knowledge prompt used when no relevant material was found."""
    messages = [ChatMessage(role="system", content=GENERAL_SYSTEM_PROMPT)]
    for turn in history:
        messages.append(ChatMessage(role=turn["role"], content=turn["content"]))
    messages.append(ChatMessage(role="user", content=query))
    return messages


async def _generate_answer(
    query: str,
    history: list[dict[str, str]],
    chunks: list[RetrievedChunk],
    grounded: bool,
) -> str:
    """
    Produce a tutor answer.

    grounded=True  → answer strictly from the retrieved material (RAG).
    grounded=False → answer from the LLM's own general knowledge.
    Falls back to a static message when no LLM is configured.
    """
    if llm_configured():
        try:
            if grounded:
                messages = build_messages(query, history, chunks, SkillLevel.INTERMEDIATE)
            else:
                messages = _general_messages(query, history)
            llm = get_llm()
            result = await llm.generate(messages, prompt_version="v1.0", max_tokens=settings.llm_max_tokens)
            if result.content:
                return result.content
        except Exception:
            logger.exception("LLM generation failed — using a static fallback")

    # No LLM configured (or it errored).
    if grounded and chunks:
        top = chunks[0].chunk_text.strip()
        excerpt = top[:800] + ("…" if len(top) > 800 else "")
        return (
            "Here's the most relevant excerpt from your course material:\n\n"
            f"{excerpt}\n\n"
            "(Configure an LLM provider — set COHERE_API_KEY — "
            "to get full conversational answers.)"
        )
    return (
        "I couldn't find this in your course material, and no LLM provider is "
        "configured, so I can't answer from general knowledge right now. "
        "Set COHERE_API_KEY to enable full answers."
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

    TODO: upsert into feedback table (one rating per message, updatable)
    """
    raise NotImplementedError
