from uuid import UUID

from pydantic import BaseModel


class CreateSessionRequest(BaseModel):
    skill_id: UUID
    document_id: UUID | None = None


class CreateSessionResponse(BaseModel):
    session_id: UUID


class SendMessageRequest(BaseModel):
    message: str


class SourceReference(BaseModel):
    chunk_id: UUID
    doc_id: UUID
    section_title: str | None = None
    page_number: int | None = None


class SendMessageResponse(BaseModel):
    response: str
    grounded: bool
    sources: list[SourceReference] = []


class MessageHistory(BaseModel):
    role: str
    content: str


class SessionHistoryResponse(BaseModel):
    session_id: UUID
    messages: list[MessageHistory]


class FeedbackRequest(BaseModel):
    rating: str   # up | down
    comment: str | None = None


class FeedbackResponse(BaseModel):
    status: str = "recorded"
