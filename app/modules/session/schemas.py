from pydantic import BaseModel


class CreateSessionRequest(BaseModel):
    module_id: str
    document_id: str | None = None


class CreateSessionResponse(BaseModel):
    session_id: str


class SendMessageRequest(BaseModel):
    message: str


class SourceReference(BaseModel):
    chunk_id: str
    doc_id: str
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
    session_id: str
    messages: list[MessageHistory]


class FeedbackRequest(BaseModel):
    rating: str   # up | down
    comment: str | None = None


class FeedbackResponse(BaseModel):
    status: str = "recorded"
