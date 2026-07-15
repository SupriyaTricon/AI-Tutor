"""
Data models for the Team 3 tutor_agent DB.

Team 3 has full read/write access to these tables.
Schema is managed via Alembic migrations in migrations/versions/.
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID


class DocumentStatus(StrEnum):
    PENDING = "pending"
    INDEXING = "indexing"
    READY = "ready"
    FAILED = "failed"


class DocumentSource(StrEnum):
    UPLOAD = "upload"
    LMS_SYNC = "lms_sync"
    URL = "url"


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
class SkillContext:
    id: int
    skill_id: UUID
    user_id: UUID
    skill_name: str
    target_role: str
    roadmap_id: UUID | None
    allowed_topics: list[str]
    courses: list[dict[str, Any]]
    skill_level: str
    synced_at: datetime
    created_at: datetime


@dataclass
class Document:
    id: int
    skill_id: UUID
    title: str
    source: DocumentSource
    storage_path: str | None
    status: DocumentStatus
    page_count: int | None
    created_at: datetime
    uploaded_by: UUID | None = None   # author — stored for admin audit, never surfaced in API responses


@dataclass
class DocumentChunk:
    id: int
    document_id: int
    skill_id: UUID  # denormalised for fast scoped retrieval
    chunk_text: str
    embedding: list[float]
    section_title: str | None
    page_number: int | None
    chunk_index: int
    created_at: datetime


@dataclass
class Session:
    id: int
    user_id: UUID
    skill_id: UUID
    skill_context_id: int
    document_id: int | None
    status: SessionStatus
    created_at: datetime
    ended_at: datetime | None


@dataclass
class Message:
    id: int
    session_id: int
    role: MessageRole
    content: str
    sources: list[dict[str, Any]] = field(default_factory=list)  # [{chunk_id, doc_id, section, page}]
    skill_level_used: str | None = None
    grounded: bool = True
    guardrail_passed: bool = True
    model_version: str | None = None
    prompt_version: str | None = None
    created_at: datetime | None = None


@dataclass
class Feedback:
    id: int
    message_id: int
    user_id: UUID
    rating: str  # up | down
    comment: str | None
    created_at: datetime


@dataclass
class GuardrailLog:
    id: int
    user_id: UUID
    session_id: int | None
    skill_id: UUID | None
    check_type: CheckType
    result: GuardrailResult
    query_snippet: str  # max 120 chars
    created_at: datetime
