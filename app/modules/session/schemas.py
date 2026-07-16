from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class Pagination(BaseModel):
    limit: int
    offset: int
    total: int
    has_more: bool


# --- Roadmaps ---------------------------------------------------------------


class RoadmapItem(BaseModel):
    skill_id: UUID
    skill_name: str
    target_role: str | None = None
    skill_level: str
    roadmap_id: UUID | None = None
    total_weeks: int
    has_active_session: bool
    last_activity: datetime | None = None


class RoadmapsResponse(BaseModel):
    user_id: UUID
    roadmaps: list[RoadmapItem]


# --- Sessions -----------------------------------------------------------------


class CreateSessionRequest(BaseModel):
    user_id: UUID
    skill_id: UUID


class CreateSessionResponse(BaseModel):
    session_id: str
    user_id: UUID
    skill_id: UUID
    skill_name: str
    skill_level: str
    target_role: str | None = None
    status: str
    created_at: datetime
    welcome_message: str | None = None
    message_count: int | None = None


class SessionSummary(BaseModel):
    session_id: str
    skill_id: UUID
    skill_name: str
    title: str | None = None
    last_message_preview: str | None = None
    message_count: int
    status: str
    last_activity: datetime | None = None
    created_at: datetime


class ListSessionsResponse(BaseModel):
    user_id: UUID
    sessions: list[SessionSummary]
    pagination: Pagination


# --- Messages -----------------------------------------------------------------


class SendMessageRequest(BaseModel):
    user_id: UUID
    message: str


class SourceReference(BaseModel):
    chunk_id: str
    document_id: str
    document_title: str | None = None
    section_title: str | None = None
    page_number: int | None = None


class SendMessageResponse(BaseModel):
    message_id: str
    response: str
    grounded: bool
    sources: list[SourceReference] = []
    skill_level_used: str | None = None
    model_version: str | None = None
    created_at: datetime
    blocked: bool = False
    blocked_reason: str | None = None


class MessageItem(BaseModel):
    message_id: str
    role: str
    content: str
    grounded: bool | None = None
    sources: list[SourceReference] = []
    created_at: datetime


class SessionHistoryResponse(BaseModel):
    session_id: str
    skill_name: str
    messages: list[MessageItem]
    pagination: Pagination


# --- Feedback -----------------------------------------------------------------


class FeedbackRequest(BaseModel):
    user_id: UUID
    message_id: str
    rating: str  # up | down
    comment: str | None = None


class FeedbackResponse(BaseModel):
    status: str = "recorded"


# --- Suggestions ----------------------------------------------------------------


class SuggestionsResponse(BaseModel):
    suggestions: list[str]


# --- Team 4 webhook -------------------------------------------------------------


class QuizResultRequest(BaseModel):
    user_id: UUID
    skill_id: UUID
    quiz_id: str
    course: str | None = None
    score: float
    pass_threshold: float
    status: str  # passed | failed
    feedback: str | None = None
    weak_topics: list[str] = []
    attempted_on: datetime | None = None


class QuizResultResponse(BaseModel):
    status: str = "received"
    session_updated: bool = False


# --- Team 4 push (roadmap completion) --------------------------------------


class RoadmapCompleteRequest(BaseModel):
    user_id: UUID


class RoadmapCompleteResponse(BaseModel):
    status: str = "completed"
    eligibility_pushed: bool
