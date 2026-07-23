"""Tests for the Team 2 roadmap client's dummy-data fallback (M5)."""
import httpx
import pytest

from app.integrations.team2_client import Team2Roadmap, fetch_roadmap


@pytest.mark.asyncio
async def test_fetch_roadmap_falls_back_on_connection_error(monkeypatch) -> None:
    async def _raise_connect_error(self, *args, **kwargs):
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr(httpx.AsyncClient, "get", _raise_connect_error)

    roadmap = await fetch_roadmap(
        "user-123", "3fa85f64-5717-4562-b3fc-2c963f66afa6", target_role_hint="AI Engineer"
    )

    assert isinstance(roadmap, Team2Roadmap)
    assert roadmap.skill_id == "3fa85f64-5717-4562-b3fc-2c963f66afa6"
    assert roadmap.target_role == "AI Engineer"
    assert roadmap.plan.total_weeks > 0
    assert len(roadmap.plan.weeks) > 0


@pytest.mark.asyncio
async def test_fetch_roadmap_falls_back_on_malformed_payload(monkeypatch) -> None:
    class _FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {"unexpected": "shape"}

    async def _fake_get(self, *args, **kwargs):
        return _FakeResponse()

    monkeypatch.setattr(httpx.AsyncClient, "get", _fake_get)

    roadmap = await fetch_roadmap("user-123", "skill-123")

    assert isinstance(roadmap, Team2Roadmap)
    assert roadmap.skill_id == "skill-123"


@pytest.mark.asyncio
async def test_fetch_roadmap_uses_real_payload_when_available(monkeypatch) -> None:
    class _FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> list[dict]:
            return [
                {
                    "roadmap_id": "a9d8bb22-f0d2-40bb-bb2e-89762324847e",
                    "user_id": "user-123",
                    "skill_id": "skill-123",
                    "current_role": "Junior Developer",
                    "target_role": "AI Engineer",
                    "status": "active",
                    "plan": {"summary": "Real plan", "total_weeks": 1, "weeks": []},
                    "created_at": "2026-07-07T09:06:52.279860Z",
                }
            ]

    async def _fake_get(self, *args, **kwargs):
        return _FakeResponse()

    monkeypatch.setattr(httpx.AsyncClient, "get", _fake_get)

    roadmap = await fetch_roadmap("user-123", "skill-123")

    assert roadmap.roadmap_id == "a9d8bb22-f0d2-40bb-bb2e-89762324847e"
    assert roadmap.plan.summary == "Real plan"


@pytest.mark.asyncio
async def test_fetch_roadmap_prefers_active_entry_among_several(monkeypatch) -> None:
    class _FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> list[dict]:
            return [
                {
                    "roadmap_id": "old-completed",
                    "skill_id": "skill-123",
                    "target_role": "AI Engineer",
                    "status": "completed",
                    "plan": {"summary": "Old plan", "total_weeks": 1, "weeks": []},
                },
                {
                    "roadmap_id": "current-active",
                    "skill_id": "skill-123",
                    "target_role": "AI Engineer",
                    "status": "active",
                    "plan": {"summary": "Current plan", "total_weeks": 2, "weeks": []},
                },
            ]

    async def _fake_get(self, *args, **kwargs):
        return _FakeResponse()

    monkeypatch.setattr(httpx.AsyncClient, "get", _fake_get)

    roadmap = await fetch_roadmap("user-123", "skill-123")

    assert roadmap.roadmap_id == "current-active"
