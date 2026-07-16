"""
Session router — all /tutor/* endpoints owned by M5 (session + chat).

user_id is passed explicitly as a request parameter (query param for GET,
body field for POST) per the v1.1 API contract — there is no bearer-token
auth. Callers are responsible for passing the correct user_id; ownership is
enforced by comparing it against the user_id stored on the resource.
"""
import logging
from datetime import date
from uuid import UUID

import asyncpg
from fastapi import APIRouter, HTTPException, Query, Response

from app.core.dependencies import SharedDB, Team3DB
from app.integrations.team4_client import EligibilityRequest, push_eligibility
from app.models.shared import SkillLevel
from app.modules.session.memory import SessionMemory
from app.modules.session.schemas import (
    CreateSessionRequest,
    CreateSessionResponse,
    FeedbackRequest,
    FeedbackResponse,
    ListSessionsResponse,
    MessageItem,
    Pagination,
    QuizResultRequest,
    QuizResultResponse,
    RoadmapCompleteRequest,
    RoadmapCompleteResponse,
    RoadmapItem,
    RoadmapsResponse,
    SendMessageRequest,
    SendMessageResponse,
    SessionHistoryResponse,
    SessionSummary,
    SourceReference,
    SuggestionsResponse,
)
from app.modules.session.service import TutorState, tutor_graph
from app.modules.session.skill_context_sync import sync_skill_context
from app.modules.session.utils import parse_jsonb

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/tutor", tags=["session"])

SKILL_LEVELS = ["beginner", "intermediate", "advanced"]


def _parse_id(raw_id: str, kind: str) -> int:
    """Parse an opaque path-param id into the internal integer PK."""
    try:
        return int(raw_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=f"{kind} {raw_id} not found.") from exc


# ---------------------------------------------------------------------------
# Roadmaps
# ---------------------------------------------------------------------------


@router.get("/roadmaps", response_model=RoadmapsResponse)
async def list_roadmaps(
    db: Team3DB,
    shared_db: SharedDB,
    user_id: UUID = Query(...),
) -> RoadmapsResponse:
    """List the skills a user can learn, sourced from Team 1's user_skill_details.
    For every skill, syncs the roadmap from Team 2 (dummy data if unavailable)."""
    skill_details = await shared_db.get_user_skill_details(user_id)
    if not skill_details:
        raise HTTPException(status_code=404, detail=f"No skill details found for user {user_id}.")

    skill_ids = [d["skill_id"] for d in skill_details]

    active_rows = await db.fetch(
        "SELECT skill_id FROM sessions "
        "WHERE user_id = $1 AND skill_id = ANY($2::uuid[]) AND status = 'active'",
        user_id,
        skill_ids,
    )
    active_skills = {r["skill_id"] for r in active_rows}

    activity_rows = await db.fetch(
        """
        SELECT s.skill_id, MAX(m.created_at) AS last_activity
        FROM sessions s
        JOIN messages m ON m.session_id = s.id
        WHERE s.user_id = $1 AND s.skill_id = ANY($2::uuid[])
        GROUP BY s.skill_id
        """,
        user_id,
        skill_ids,
    )
    activity_by_skill = {r["skill_id"]: r["last_activity"] for r in activity_rows}

    roadmaps = []
    for detail in skill_details:
        skill_id = detail["skill_id"]
        ctx = await sync_skill_context(db, user_id, skill_id, detail)
        roadmaps.append(
            RoadmapItem(
                skill_id=skill_id,
                skill_name=ctx.skill_name,
                target_role=ctx.target_role,
                skill_level=ctx.skill_level,
                roadmap_id=ctx.roadmap_id,
                total_weeks=ctx.total_weeks,
                has_active_session=skill_id in active_skills,
                last_activity=activity_by_skill.get(skill_id),
            )
        )

    return RoadmapsResponse(user_id=user_id, roadmaps=roadmaps)


# ---------------------------------------------------------------------------
# Sessions
# ---------------------------------------------------------------------------


@router.post("/sessions", status_code=201, response_model=CreateSessionResponse)
async def create_session(
    body: CreateSessionRequest,
    db: Team3DB,
    shared_db: SharedDB,
    response: Response,
) -> CreateSessionResponse:
    """Open or resume a tutor session for a user on a skill (idempotent).

    Syncs the skill_contexts cache from Team 2's roadmap API (dummy data if
    unavailable) on every call — this is the "session creation + periodic
    refresh" sync point per the cross-team dependency contract.
    """
    skill_detail = await shared_db.get_user_skill_detail(body.user_id, body.skill_id)
    if not skill_detail:
        raise HTTPException(
            status_code=403,
            detail=f"No skill details found for user {body.user_id} and skill {body.skill_id}.",
        )

    ctx = await sync_skill_context(db, body.user_id, body.skill_id, skill_detail)

    existing = await db.fetchrow(
        "SELECT id, status, created_at FROM sessions "
        "WHERE user_id = $1 AND skill_id = $2 AND status = 'active'",
        body.user_id,
        body.skill_id,
    )
    if existing:
        message_count = await db.fetchval(
            "SELECT COUNT(*) FROM messages WHERE session_id = $1", existing["id"]
        )
        response.status_code = 200
        return CreateSessionResponse(
            session_id=str(existing["id"]),
            user_id=body.user_id,
            skill_id=body.skill_id,
            skill_name=ctx.skill_name,
            skill_level=ctx.skill_level,
            target_role=ctx.target_role,
            status=existing["status"],
            created_at=existing["created_at"],
            message_count=message_count,
        )

    row = await db.fetchrow(
        """
        INSERT INTO sessions (user_id, skill_id, skill_context_id, status)
        VALUES ($1, $2, $3, 'active')
        RETURNING id, created_at
        """,
        body.user_id,
        body.skill_id,
        ctx.id,
    )
    if not row:
        raise HTTPException(status_code=500, detail="Failed to create session.")

    welcome_message = (
        f"Hi! I'm your AI tutor for {ctx.skill_name}. Ask me anything about your "
        "course material — I can also pull context from PDFs you upload."
    )
    memory = SessionMemory(db)
    await memory.save_message(row["id"], "assistant", welcome_message, grounded=False)

    return CreateSessionResponse(
        session_id=str(row["id"]),
        user_id=body.user_id,
        skill_id=body.skill_id,
        skill_name=ctx.skill_name,
        skill_level=ctx.skill_level,
        target_role=ctx.target_role,
        status="active",
        created_at=row["created_at"],
        welcome_message=welcome_message,
    )


@router.get("/sessions", response_model=ListSessionsResponse)
async def list_sessions(
    db: Team3DB,
    user_id: UUID = Query(...),
    skill_id: UUID | None = Query(None),
    roadmap_id: UUID | None = Query(None),
    status: str = Query("all"),
    limit: int = Query(20, ge=1, le=50),
    offset: int = Query(0, ge=0),
) -> ListSessionsResponse:
    """List a user's tutor sessions (chat history sidebar), most recent first.

    roadmap_id filters against the skill's currently-synced roadmap
    (skill_contexts.roadmap_id) — sessions don't pin the roadmap_id that was
    active when they were created, since skill_contexts is a single upserted
    row per (user, skill) that gets refreshed on every Team 2 sync.
    """
    if status not in ("active", "ended", "all"):
        raise HTTPException(status_code=400, detail="status must be one of active, ended, all.")

    conditions = ["s.user_id = $1"]
    params: list[object] = [user_id]
    if skill_id is not None:
        params.append(skill_id)
        conditions.append(f"s.skill_id = ${len(params)}")
    if roadmap_id is not None:
        params.append(roadmap_id)
        conditions.append(f"sc.roadmap_id = ${len(params)}")
    if status != "all":
        params.append(status)
        conditions.append(f"s.status = ${len(params)}")
    where_clause = " AND ".join(conditions)

    total = await db.fetchval(
        f"""
        SELECT COUNT(*) FROM sessions s
        JOIN skill_contexts sc ON sc.id = s.skill_context_id
        WHERE {where_clause}
        """,
        *params,
    )

    limit_idx = len(params) + 1
    offset_idx = len(params) + 2
    rows = await db.fetch(
        f"""
        SELECT
            s.id, s.skill_id, sc.skill_name, s.status, s.created_at,
            (SELECT COUNT(*) FROM messages m WHERE m.session_id = s.id) AS message_count,
            (
                SELECT content FROM messages m
                WHERE m.session_id = s.id AND m.role = 'user'
                ORDER BY m.created_at ASC LIMIT 1
            ) AS first_user_message,
            (
                SELECT content FROM messages m
                WHERE m.session_id = s.id
                ORDER BY m.created_at DESC LIMIT 1
            ) AS last_message,
            (SELECT MAX(m.created_at) FROM messages m WHERE m.session_id = s.id) AS last_activity
        FROM sessions s
        JOIN skill_contexts sc ON sc.id = s.skill_context_id
        WHERE {where_clause}
        ORDER BY COALESCE(
            (SELECT MAX(m2.created_at) FROM messages m2 WHERE m2.session_id = s.id), s.created_at
        ) DESC
        LIMIT ${limit_idx} OFFSET ${offset_idx}
        """,
        *params,
        limit,
        offset,
    )

    sessions = [
        SessionSummary(
            session_id=str(r["id"]),
            skill_id=r["skill_id"],
            skill_name=r["skill_name"],
            title=(r["first_user_message"][:50] if r["first_user_message"] else None),
            last_message_preview=r["last_message"],
            message_count=r["message_count"],
            status=r["status"],
            last_activity=(r["last_activity"] or r["created_at"]),
            created_at=r["created_at"],
        )
        for r in rows
    ]

    return ListSessionsResponse(
        user_id=user_id,
        sessions=sessions,
        pagination=Pagination(
            limit=limit, offset=offset, total=total, has_more=offset + len(sessions) < total
        ),
    )


# ---------------------------------------------------------------------------
# Messages
# ---------------------------------------------------------------------------


async def _fetch_document_titles(db: asyncpg.Connection, doc_ids: set[str]) -> dict[str, str]:
    int_ids = [int(d) for d in doc_ids if d.isdigit()]
    if not int_ids:
        return {}
    rows = await db.fetch("SELECT id, title FROM documents WHERE id = ANY($1::int[])", int_ids)
    return {str(r["id"]): r["title"] for r in rows}


@router.post("/sessions/{session_id}/messages", response_model=SendMessageResponse)
async def send_message(
    session_id: str,
    body: SendMessageRequest,
    db: Team3DB,
) -> SendMessageResponse:
    """Send a message through the pipeline: input guardrail → retrieval → LLM → output guardrail."""
    sid = _parse_id(session_id, "Session")

    session_row = await db.fetchrow(
        """
        SELECT
            s.id, s.user_id, s.skill_id, s.status, sc.skill_level,
            sc.skill_name, sc.target_role, sc.allowed_topics, sc.roadmap_summary
        FROM sessions s
        JOIN skill_contexts sc ON sc.id = s.skill_context_id
        WHERE s.id = $1
        """,
        sid,
    )
    if not session_row:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found.")
    if session_row["user_id"] != body.user_id:
        raise HTTPException(status_code=403, detail="Session belongs to another user.")
    if session_row["status"] != "active":
        raise HTTPException(status_code=409, detail=f"Session {session_id} is not active.")

    try:
        skill_level = SkillLevel(session_row["skill_level"])
    except ValueError:
        skill_level = SkillLevel.INTERMEDIATE

    memory = SessionMemory(db)
    history = await memory.get_history(sid)

    initial_state: TutorState = {
        "session_id": sid,
        "user_id": body.user_id,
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
        "blocked_reason": None,
        "skill_name": session_row["skill_name"],
        "target_role": session_row["target_role"],
        "roadmap_summary": session_row["roadmap_summary"],
        "allowed_topics": list(session_row["allowed_topics"] or []),
    }

    final_state: TutorState = await tutor_graph.ainvoke(
        initial_state,
        config={"configurable": {"db": db}},
    )

    await memory.save_message(
        sid, "user", body.message, guardrail_passed=final_state["guardrail_passed"]
    )

    blocked = not final_state["guardrail_passed"]

    doc_titles = await _fetch_document_titles(db, {chunk.doc_id for chunk in final_state["chunks"]})
    sources = [
        SourceReference(
            chunk_id=chunk.chunk_id,
            document_id=chunk.doc_id,
            document_title=doc_titles.get(chunk.doc_id),
            section_title=chunk.section_title,
            page_number=chunk.page_number,
        )
        for chunk in final_state["chunks"]
    ]

    message_id, created_at = await memory.save_message(
        sid,
        "assistant",
        final_state["response"],
        grounded=final_state["grounded"],
        guardrail_passed=final_state["guardrail_passed"],
        sources=[s.model_dump() for s in sources] or None,
        model_version=final_state["model_version"] or None,
        prompt_version=final_state["prompt_version"] or None,
        skill_level_used=skill_level.value,
    )

    return SendMessageResponse(
        message_id=str(message_id),
        response=final_state["response"],
        grounded=final_state["grounded"],
        sources=[] if blocked else sources,
        skill_level_used=skill_level.value,
        model_version=final_state["model_version"] or None,
        created_at=created_at,
        blocked=blocked,
        blocked_reason=final_state["blocked_reason"] if blocked else None,
    )


@router.get("/sessions/{session_id}/messages", response_model=SessionHistoryResponse)
async def get_session_messages(
    session_id: str,
    db: Team3DB,
    user_id: UUID = Query(...),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> SessionHistoryResponse:
    """Full message history for a session."""
    sid = _parse_id(session_id, "Session")

    session_row = await db.fetchrow(
        """
        SELECT s.id, s.user_id, sc.skill_name
        FROM sessions s
        JOIN skill_contexts sc ON sc.id = s.skill_context_id
        WHERE s.id = $1
        """,
        sid,
    )
    if not session_row:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found.")
    if session_row["user_id"] != user_id:
        raise HTTPException(status_code=403, detail="Session belongs to another user.")

    total = await db.fetchval("SELECT COUNT(*) FROM messages WHERE session_id = $1", sid)
    rows = await db.fetch(
        """
        SELECT id, role, content, grounded, sources, created_at
        FROM messages
        WHERE session_id = $1
        ORDER BY created_at ASC, id ASC
        LIMIT $2 OFFSET $3
        """,
        sid,
        limit,
        offset,
    )

    messages = []
    for r in rows:
        raw_sources = parse_jsonb(r["sources"]) or []
        sources = (
            [SourceReference(**s) for s in raw_sources] if isinstance(raw_sources, list) else []
        )
        # grounded/sources only mean anything for assistant replies — the
        # messages table defaults grounded=True for every row regardless of
        # role, so mask it here rather than surface a meaningless value.
        is_assistant = r["role"] == "assistant"
        messages.append(
            MessageItem(
                message_id=str(r["id"]),
                role=r["role"],
                content=r["content"],
                grounded=r["grounded"] if is_assistant else None,
                sources=sources if is_assistant else [],
                created_at=r["created_at"],
            )
        )

    return SessionHistoryResponse(
        session_id=str(sid),
        skill_name=session_row["skill_name"],
        messages=messages,
        pagination=Pagination(
            limit=limit, offset=offset, total=total, has_more=offset + len(messages) < total
        ),
    )


# ---------------------------------------------------------------------------
# Feedback & suggestions
# ---------------------------------------------------------------------------


@router.post("/sessions/{session_id}/feedback", response_model=FeedbackResponse)
async def post_feedback(
    session_id: str,
    body: FeedbackRequest,
    db: Team3DB,
) -> FeedbackResponse:
    """Rate an assistant response. One rating per message; resubmitting updates it."""
    sid = _parse_id(session_id, "Session")
    mid = _parse_id(body.message_id, "Message")

    if body.rating not in ("up", "down"):
        raise HTTPException(status_code=400, detail="rating must be 'up' or 'down'.")

    message_row = await db.fetchrow(
        """
        SELECT m.id
        FROM messages m
        JOIN sessions s ON s.id = m.session_id
        WHERE m.id = $1 AND m.session_id = $2 AND s.user_id = $3
        """,
        mid,
        sid,
        body.user_id,
    )
    if not message_row:
        raise HTTPException(
            status_code=404,
            detail=f"Message {body.message_id} not found in session {session_id}.",
        )

    await db.execute(
        """
        INSERT INTO feedback (message_id, user_id, rating, comment)
        VALUES ($1, $2, $3, $4)
        ON CONFLICT (message_id)
        DO UPDATE SET rating = EXCLUDED.rating, comment = EXCLUDED.comment
        """,
        mid,
        body.user_id,
        body.rating,
        body.comment,
    )
    return FeedbackResponse()


@router.get("/sessions/{session_id}/suggestions", response_model=SuggestionsResponse)
async def get_suggestions(
    session_id: str,
    db: Team3DB,
    user_id: UUID = Query(...),
) -> SuggestionsResponse:
    """Quick-prompt pills for the chat screen."""
    sid = _parse_id(session_id, "Session")

    row = await db.fetchrow(
        """
        SELECT s.user_id, sc.skill_name, sc.allowed_topics
        FROM sessions s
        JOIN skill_contexts sc ON sc.id = s.skill_context_id
        WHERE s.id = $1
        """,
        sid,
    )
    if not row:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found.")
    if row["user_id"] != user_id:
        raise HTTPException(status_code=403, detail="Session belongs to another user.")

    topics = row["allowed_topics"] or []
    if topics:
        suggestions = [f"Can you explain {topic}?" for topic in topics[:4]]
    else:
        skill_name = row["skill_name"]
        suggestions = [
            f"What are the key concepts in {skill_name}?",
            f"Can you summarize the fundamentals of {skill_name}?",
            "What should I learn next?",
            "Can you quiz me on what I've learned so far?",
        ]
    return SuggestionsResponse(suggestions=suggestions)


# ---------------------------------------------------------------------------
# Team 4 — quiz result webhook
# ---------------------------------------------------------------------------


@router.post("/hooks/quiz-result", response_model=QuizResultResponse)
async def quiz_result_webhook(
    body: QuizResultRequest,
    db: Team3DB,
    shared_db: SharedDB,
) -> QuizResultResponse:
    """Team 4 notifies us of quiz results. On failure, injects a system message
    focusing the active session on weak topics. On pass, may bump skill_level."""
    skill_detail = await shared_db.get_user_skill_detail(body.user_id, body.skill_id)
    if not skill_detail:
        raise HTTPException(status_code=404, detail="User or skill not found.")

    session_updated = False
    memory = SessionMemory(db)

    if body.status == "failed":
        active_session = await db.fetchrow(
            "SELECT id FROM sessions WHERE user_id = $1 AND skill_id = $2 AND status = 'active'",
            body.user_id,
            body.skill_id,
        )
        if active_session and body.weak_topics:
            topics_str = ", ".join(body.weak_topics)
            content = (
                f"The learner just failed quiz '{body.quiz_id}' for "
                f"{body.course or 'this course'} (score {body.score}, "
                f"pass threshold {body.pass_threshold}). Focus upcoming "
                f"answers on these weak topics: {topics_str}."
            )
            await memory.save_message(active_session["id"], "system", content)
            session_updated = True
    elif body.status == "passed":
        current_level = await db.fetchval(
            """
            SELECT skill_level FROM skill_contexts
            WHERE user_id = $1 AND skill_id = $2
            ORDER BY synced_at DESC LIMIT 1
            """,
            body.user_id,
            body.skill_id,
        )
        if current_level in SKILL_LEVELS:
            idx = SKILL_LEVELS.index(current_level)
            if idx < len(SKILL_LEVELS) - 1:
                await db.execute(
                    "UPDATE skill_contexts SET skill_level = $1 "
                    "WHERE user_id = $2 AND skill_id = $3",
                    SKILL_LEVELS[idx + 1],
                    body.user_id,
                    body.skill_id,
                )
                session_updated = True

    return QuizResultResponse(status="received", session_updated=session_updated)


# ---------------------------------------------------------------------------
# Team 4 — roadmap completion push
# ---------------------------------------------------------------------------


async def _mine_learned_topics(db: asyncpg.Connection, user_id: UUID, skill_id: UUID) -> list[str]:
    """Best-effort 'topics learned' signal: distinct section titles that
    grounded assistant responses actually cited, across every session the
    user has had for this skill."""
    rows = await db.fetch(
        """
        SELECT DISTINCT src ->> 'section_title' AS section_title
        FROM messages m
        JOIN sessions s ON s.id = m.session_id
        CROSS JOIN LATERAL jsonb_array_elements(COALESCE(m.sources, '[]'::jsonb)) AS src
        WHERE s.user_id = $1 AND s.skill_id = $2
          AND m.role = 'assistant' AND m.grounded
          AND src ->> 'section_title' IS NOT NULL
        """,
        user_id,
        skill_id,
    )
    return [r["section_title"] for r in rows if r["section_title"]]


@router.post("/roadmaps/{skill_id}/complete", response_model=RoadmapCompleteResponse)
async def complete_roadmap(
    skill_id: UUID,
    body: RoadmapCompleteRequest,
    db: Team3DB,
    shared_db: SharedDB,
) -> RoadmapCompleteResponse:
    """Mark a roadmap as complete and push a completion notification to Team 4.

    topics sent = the roadmap's defined topics (skill_contexts.allowed_topics)
    plus any additional topics the learner covered in conversation (grounded
    section titles actually cited across their sessions for this skill).
    """
    skill_detail = await shared_db.get_user_skill_detail(body.user_id, skill_id)
    if not skill_detail:
        raise HTTPException(
            status_code=403, detail=f"Skill {skill_id} is not assigned to user {body.user_id}."
        )

    context_row = await db.fetchrow(
        """
        SELECT skill_name, roadmap_id, allowed_topics, skill_level
        FROM skill_contexts
        WHERE user_id = $1 AND skill_id = $2
        """,
        body.user_id,
        skill_id,
    )
    if not context_row:
        raise HTTPException(
            status_code=404,
            detail=f"No roadmap found for skill {skill_id}. Start a session first.",
        )

    learned_topics = await _mine_learned_topics(db, body.user_id, skill_id)
    allowed_topics = list(context_row["allowed_topics"] or [])
    skill_name = context_row["skill_name"]
    topics = list(dict.fromkeys([*allowed_topics, *learned_topics])) or [skill_name]

    user_details = await shared_db.get_user_details(body.user_id)
    employee_name = None
    if user_details:
        employee_name = user_details.get("username") or user_details.get("gmail")

    payload = EligibilityRequest(
        employee_id=str(body.user_id),
        employee_name=employee_name,
        course_id=str(context_row["roadmap_id"] or skill_id),
        course_name=skill_name,
        module_id=None,
        module_name=skill_name,
        topics=topics,
        difficulty=(context_row["skill_level"] or "beginner").capitalize(),
        completion_date=date.today(),
    )
    pushed = await push_eligibility(payload)

    return RoadmapCompleteResponse(status="completed", eligibility_pushed=pushed)
