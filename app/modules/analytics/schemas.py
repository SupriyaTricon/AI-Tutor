from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class UserSummaryResponse(BaseModel):
    user_id: UUID
    total_sessions: int
    total_messages: int
    total_questions_asked: int
    total_documents_uploaded: int
    avg_messages_per_session: float
    grounded_response_rate: float
    feedback_given: int
    thumbs_up_rate: float
    first_interaction: datetime | None
    last_interaction: datetime | None
    active_skills_count: int
    completed_skills_count: int


class SkillBreakdown(BaseModel):
    skill_id: UUID
    skill_name: str
    skill_level: str | None = None
    target_role: str | None = None
    session_count: int
    total_messages: int
    total_questions: int
    documents_uploaded: int
    grounded_response_rate: float
    thumbs_up_rate: float
    last_interaction: datetime | None
    top_topics_asked: list[str] = []
    guardrail_blocks: int


class UserSkillsResponse(BaseModel):
    user_id: UUID
    skills: list[SkillBreakdown]


class TopSkill(BaseModel):
    skill_name: str
    session_count: int


class TopUngroundedSkill(BaseModel):
    skill_name: str
    grounded_rate: float


class PeriodRange(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    from_: date = Field(alias="from")
    to: date


class OverviewResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    period: PeriodRange
    total_users: int
    active_users: int
    total_sessions: int
    total_messages: int
    avg_session_length_messages: float
    grounded_response_rate: float
    thumbs_up_rate: float
    documents_uploaded: int
    guardrail_block_rate: float
    top_skills: list[TopSkill]
    top_ungrounded_skills: list[TopUngroundedSkill]
