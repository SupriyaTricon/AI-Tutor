"""
Data models for the Team 3 tutor_agent DB.

Team 3 has full read/write access to these tables.
Schema is managed via Alembic migrations in migrations/versions/.
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum


class DocumentStatus(StrEnum):
    PENDING = "pending"
    INDEXING = "indexing"
    READY = "ready"
    FAILED = "failed"


class MessageRole(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class SessionStatus(StrEnum):
    ACTIVE = "active"
    ENDED = "ended"
    EXPIRED = "expired"


class CheckType(StrEnum):
    INPUT_SCOPE = "input_scope"
    OUTPUT_SCOPE = "output_scope"
    PII = "pii"


class GuardrailResult(StrEnum):
    BLOCKED = "blocked"
    FLAGGED = "flagged"
    PASSED = "passed"


@dataclass
class Document:
    id: str
    module_id: str
    title: str | None
    source: str  # upload | lms_sync
    storage_path: str | None
    status: DocumentStatus
    page_count: int | None
    created_at: datetime


@dataclass
class DocumentChunk:
    id: str
    document_id: str
    module_id: str  # denormalised for fast scoped retrieval
    chunk_text: str
    embedding: list[float]
    section_title: str | None
    page_number: int | None
    chunk_index: int
    created_at: datetime


@dataclass
class Session:
    id: str
    user_id: str
    module_id: str
    document_id: str | None
    status: SessionStatus
    created_at: datetime
    ended_at: datetime | None


@dataclass
class Message:
    id: str
    session_id: str
    role: MessageRole
    content: str
    sources: list[dict] = field(default_factory=list)  # [{chunk_id, doc_id, section, page}]
    skill_level_used: str | None = None
    grounded: bool = True
    guardrail_passed: bool = True
    model_version: str | None = None
    prompt_version: str | None = None
    created_at: datetime | None = None


@dataclass
class Feedback:
    id: str
    message_id: str
    user_id: str
    rating: str  # up | down
    comment: str | None
    created_at: datetime


@dataclass
class GuardrailLog:
    id: str
    user_id: str
    session_id: str | None
    check_type: CheckType
    result: GuardrailResult
    query_snippet: str  # max 120 chars
    created_at: datetime
