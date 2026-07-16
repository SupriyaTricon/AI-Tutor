"""
Read-only data models sourced from the central shared DB.

Team 3 never writes to these tables. The shared DB is owned by the platform
and contains auth-linked users and their skill-path details.
"""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID


class SkillLevel(StrEnum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


@dataclass(frozen=True)
class User:
    """Row from shared.users."""

    user_id: UUID
    gmail: str
    user_role: str
    reports_to: UUID | None
    created_at: datetime
    username: str | None


@dataclass(frozen=True)
class UserSkillDetails:
    """Row from shared.user_skill_details."""

    skill_id: UUID
    user_id: UUID
    current_role: str | None
    targeted_role: str | None
    skills_assessment: dict[str, Any]
    skills_gap_analysis: dict[str, Any]
    role_alignment: str | None
    resume_path: str | None
    is_skill_path_completed: str
    created_at: datetime
