from uuid import UUID

from pydantic import BaseModel


class CreateSessionRequest(BaseModel):
    # The frontend scopes a chat to a "module" (a skill). Either identifier works.
    module_id: str | None = None
    skill_id: UUID | None = None
    document_id: int | None = None


class CreateSessionResponse(BaseModel):
    session_id: int


class MessageHistory(BaseModel):
    role: str
    content: str


class SendMessageRequest(BaseModel):
    message: str
    history: list[MessageHistory] = []
    doc_context: str | None = None


class SourceReference(BaseModel):
    chunk_id: str
    doc_id: str
    section_title: str | None = None
    page_number: int | None = None


class SendMessageResponse(BaseModel):
    response: str
    grounded: bool
    sources: list[SourceReference] = []


class SessionHistoryResponse(BaseModel):
    session_id: int
    messages: list[MessageHistory]


class FeedbackRequest(BaseModel):
    rating: str   # up | down
    comment: str | None = None


class FeedbackResponse(BaseModel):
    status: str = "recorded"
