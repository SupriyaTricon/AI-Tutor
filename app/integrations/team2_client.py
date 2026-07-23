"""
Team 2 (Recommendation) integration — fetches the learning roadmap for a skill.

Team 2's API is not yet reliably available. Any failure — connection error,
timeout, non-2xx response, or a payload that doesn't validate against the
contract — falls back to a randomly chosen dummy roadmap built to the same
shape, so skill_contexts sync (and everything downstream: roadmaps listing,
session creation) keeps working while Team 2 is offline.
"""
import logging
import random
import uuid
from datetime import UTC, datetime

import httpx
from pydantic import BaseModel, ValidationError

from app.core.config import settings

logger = logging.getLogger(__name__)


class Team2Course(BaseModel):
    course_id: str
    course_name: str
    provider: str | None = None
    url: str | None = None
    duration_hours: int | None = None
    skills_taught: list[str] = []


class Team2Week(BaseModel):
    week: int
    focus: str | None = None
    skills: list[str] = []
    courses: list[Team2Course] = []
    activities: list[str] = []


class Team2Plan(BaseModel):
    summary: str | None = None
    total_weeks: int = 0
    weeks: list[Team2Week] = []


class Team2Roadmap(BaseModel):
    roadmap_id: str
    skill_id: str
    target_role: str | None = None
    status: str = "active"
    plan: Team2Plan
    created_at: str | None = None


async def fetch_roadmap(
    user_id: str, skill_id: str, target_role_hint: str | None = None
) -> Team2Roadmap:
    """
    Fetch the learning roadmap for a user's skill from Team 2.

    Team 2 returns a list of roadmaps scoped to the requested skill_id — an
    "active" one is preferred, falling back to the first entry when none is
    marked active.

    On any failure, logs a warning and returns a dummy roadmap instead of
    raising — callers should never have to special-case Team 2 being down.
    """
    url = f"{settings.team2_api_base_url}/employees/{user_id}/roadmaps"
    headers = {"Accept": "application/json"}
    if settings.team2_api_token:
        headers["Authorization"] = f"Bearer {settings.team2_api_token}"

    try:
        async with httpx.AsyncClient(timeout=settings.team2_api_timeout_seconds) as client:
            response = await client.get(url, headers=headers, params={"skill_id": skill_id})
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, list) or not payload:
                raise ValueError("Expected a non-empty list of roadmaps")
            roadmaps = [Team2Roadmap.model_validate(item) for item in payload]
            return next((r for r in roadmaps if r.status == "active"), roadmaps[0])
    except (httpx.HTTPError, ValidationError, ValueError) as exc:
        logger.warning(
            "Team 2 roadmap fetch failed for user_id=%s skill_id=%s (%s) — using dummy roadmap.",
            user_id,
            skill_id,
            exc,
        )
        return _dummy_roadmap(skill_id, target_role_hint)


def _dummy_roadmap(skill_id: str, target_role_hint: str | None) -> Team2Roadmap:
    template = random.choice(_DUMMY_ROADMAPS)
    roadmap = template.model_copy(deep=True)
    roadmap.roadmap_id = str(uuid.uuid4())
    roadmap.skill_id = skill_id
    if target_role_hint:
        roadmap.target_role = target_role_hint
    roadmap.created_at = datetime.now(UTC).isoformat()
    return roadmap


_DUMMY_ROADMAPS: list[Team2Roadmap] = [
    Team2Roadmap(
        roadmap_id="dummy",
        skill_id="dummy",
        target_role="AI Engineer",
        status="active",
        plan=Team2Plan(
            summary="A 4-week roadmap to build practical AI engineering fundamentals.",
            total_weeks=4,
            weeks=[
                Team2Week(
                    week=1,
                    focus="Python and data handling foundations.",
                    skills=["Python", "Data Preprocessing", "Pandas"],
                    courses=[
                        Team2Course(
                            course_id=str(uuid.uuid4()),
                            course_name="Python for Data Science",
                            provider="Coursera",
                            url="https://www.coursera.org/learn/python-data-science",
                            duration_hours=20,
                            skills_taught=["Python", "Pandas"],
                        ),
                    ],
                    activities=[
                        "Set up a Python virtual environment.",
                        "Clean a sample dataset with pandas.",
                    ],
                ),
                Team2Week(
                    week=2,
                    focus="Core machine learning concepts.",
                    skills=["Supervised Learning", "Model Evaluation"],
                    courses=[
                        Team2Course(
                            course_id=str(uuid.uuid4()),
                            course_name="Machine Learning Specialization",
                            provider="Coursera",
                            url="https://www.coursera.org/specializations/machine-learning-introduction",
                            duration_hours=25,
                            skills_taught=["Supervised Learning", "Model Evaluation"],
                        ),
                    ],
                    activities=[
                        "Train a classifier on a toy dataset.",
                        "Evaluate precision/recall.",
                    ],
                ),
                Team2Week(
                    week=3,
                    focus="Deep learning and neural networks.",
                    skills=["Neural Networks", "PyTorch"],
                    courses=[
                        Team2Course(
                            course_id=str(uuid.uuid4()),
                            course_name="Deep Learning Specialization",
                            provider="Coursera",
                            url="https://www.coursera.org/specializations/deep-learning",
                            duration_hours=30,
                            skills_taught=["Neural Networks", "PyTorch"],
                        ),
                    ],
                    activities=["Build a small feed-forward network."],
                ),
                Team2Week(
                    week=4,
                    focus="Deploying and serving AI models.",
                    skills=["Model Serving", "APIs for ML"],
                    courses=[
                        Team2Course(
                            course_id=str(uuid.uuid4()),
                            course_name="MLOps Fundamentals",
                            provider="Coursera",
                            url="https://www.coursera.org/learn/mlops-fundamentals",
                            duration_hours=15,
                            skills_taught=["Model Serving", "APIs for ML"],
                        ),
                    ],
                    activities=["Wrap a trained model in a REST API."],
                ),
            ],
        ),
    ),
    Team2Roadmap(
        roadmap_id="dummy",
        skill_id="dummy",
        target_role="Backend Developer",
        status="active",
        plan=Team2Plan(
            summary="A 3-week roadmap to strengthen backend engineering fundamentals.",
            total_weeks=3,
            weeks=[
                Team2Week(
                    week=1,
                    focus="API design and REST fundamentals.",
                    skills=["REST APIs", "HTTP", "FastAPI"],
                    courses=[
                        Team2Course(
                            course_id=str(uuid.uuid4()),
                            course_name="Building RESTful APIs",
                            provider="Udemy",
                            url="https://www.udemy.com/course/rest-api",
                            duration_hours=12,
                            skills_taught=["REST APIs", "FastAPI"],
                        ),
                    ],
                    activities=["Design a REST resource model for a small app."],
                ),
                Team2Week(
                    week=2,
                    focus="Databases and persistence.",
                    skills=["SQL", "PostgreSQL", "Indexing"],
                    courses=[
                        Team2Course(
                            course_id=str(uuid.uuid4()),
                            course_name="Database Design and Optimization",
                            provider="Pluralsight",
                            url="https://www.pluralsight.com/courses/database-design",
                            duration_hours=18,
                            skills_taught=["SQL", "Indexing"],
                        ),
                    ],
                    activities=["Write and optimize a slow SQL query."],
                ),
                Team2Week(
                    week=3,
                    focus="Scalability and system design basics.",
                    skills=["Caching", "Load Balancing", "System Design"],
                    courses=[
                        Team2Course(
                            course_id=str(uuid.uuid4()),
                            course_name="Grokking the System Design Interview",
                            provider="Educative",
                            url="https://www.educative.io/courses/grokking-the-system-design-interview",
                            duration_hours=20,
                            skills_taught=["Caching", "Load Balancing"],
                        ),
                    ],
                    activities=["Sketch a caching strategy for a read-heavy service."],
                ),
            ],
        ),
    ),
    Team2Roadmap(
        roadmap_id="dummy",
        skill_id="dummy",
        target_role="Data Analyst",
        status="active",
        plan=Team2Plan(
            summary="A 3-week roadmap covering core data analysis skills.",
            total_weeks=3,
            weeks=[
                Team2Week(
                    week=1,
                    focus="Data wrangling and visualization.",
                    skills=["Excel", "SQL", "Data Visualization"],
                    courses=[
                        Team2Course(
                            course_id=str(uuid.uuid4()),
                            course_name="Data Analysis with Excel and SQL",
                            provider="Coursera",
                            url="https://www.coursera.org/learn/data-analysis",
                            duration_hours=15,
                            skills_taught=["SQL", "Data Visualization"],
                        ),
                    ],
                    activities=["Build a summary dashboard from a sample dataset."],
                ),
                Team2Week(
                    week=2,
                    focus="Statistics for analysts.",
                    skills=["Descriptive Statistics", "Hypothesis Testing"],
                    courses=[
                        Team2Course(
                            course_id=str(uuid.uuid4()),
                            course_name="Statistics with Python",
                            provider="edX",
                            url="https://www.edx.org/learn/statistics",
                            duration_hours=20,
                            skills_taught=["Hypothesis Testing"],
                        ),
                    ],
                    activities=["Run a hypothesis test on a real dataset."],
                ),
                Team2Week(
                    week=3,
                    focus="Storytelling with data.",
                    skills=["Dashboards", "Tableau", "Reporting"],
                    courses=[
                        Team2Course(
                            course_id=str(uuid.uuid4()),
                            course_name="Tableau for Data Analysts",
                            provider="Udemy",
                            url="https://www.udemy.com/course/tableau",
                            duration_hours=10,
                            skills_taught=["Dashboards", "Tableau"],
                        ),
                    ],
                    activities=["Publish an interactive Tableau dashboard."],
                ),
            ],
        ),
    ),
]
