"""Tests for the input scope guardrail (M2)."""
from uuid import uuid4

import pytest

from app.modules.guardrail.input_guard import InputGuardrail, SNIPPET_MAX_LEN

class FakeDB:
    def __init__(self, allowed_topics: list[str] | None) -> None:
        self.allowed_topics = allowed_topics
        self.logged: list[tuple[object, ...]] = []

    async def fetchrow(self, query: str, user_id: object, skill_id: object) -> dict[str, object] | None:
        _ = (query, user_id, skill_id)
        if self.allowed_topics is None:
            return None
        return {"allowed_topics": self.allowed_topics}

    async def execute(self, query: str, *args: object) -> str:
        self.logged.append((query, *args))
        return "INSERT 0 1"

@pytest.mark.asyncio
class TestInputGuardrail:
    async def test_in_scope_query_passes(self, monkeypatch: pytest.MonkeyPatch) -> None:
        db = FakeDB(allowed_topics=["python basics", "loops and conditions"])
        guard = InputGuardrail(db=db)  # type: ignore[arg-type]

        async def mock_embed_chunks(texts: list[str]) -> list[list[float]]:
            _ = texts
            return [
                [1.0, 0.0],
                [0.95, 0.05],
                [0.90, 0.10],
            ]

        monkeypatch.setattr("app.modules.guardrail.input_guard.embed_chunks", mock_embed_chunks)

        result = await guard.check(query="Explain loops", skill_id=uuid4(), user_id=uuid4())

        assert result.passed is True
        assert result.check_type == "input_scope"
        assert db.logged == []

    async def test_out_of_scope_query_blocked(self, monkeypatch: pytest.MonkeyPatch) -> None:
        db = FakeDB(allowed_topics=["python basics"])
        guard = InputGuardrail(db=db)  # type: ignore[arg-type]

        async def mock_embed_chunks(texts: list[str]) -> list[list[float]]:
            _ = texts
            return [
                [0.0, 1.0],
                [1.0, 0.0],
            ]

        monkeypatch.setattr("app.modules.guardrail.input_guard.embed_chunks", mock_embed_chunks)

        result = await guard.check(query="Tell me about payroll", skill_id=uuid4(), user_id=uuid4())

        assert result.passed is False
        assert result.check_type == "input_scope"
        assert result.reason is not None

    async def test_no_allowed_topics_passes_through(self, monkeypatch: pytest.MonkeyPatch) -> None:
        db = FakeDB(allowed_topics=None)
        guard = InputGuardrail(db=db)  # type: ignore[arg-type]

        async def mock_embed_chunks(texts: list[str]) -> list[list[float]]:
            raise AssertionError(f"embed_chunks should not be called when no topics exist: {texts}")

        monkeypatch.setattr("app.modules.guardrail.input_guard.embed_chunks", mock_embed_chunks)

        result = await guard.check(query="Any query", skill_id=uuid4(), user_id=uuid4())

        assert result.passed is True
        assert db.logged == []

    async def test_blocked_query_is_logged(self, monkeypatch: pytest.MonkeyPatch) -> None:
        db = FakeDB(allowed_topics=["python basics"])
        guard = InputGuardrail(db=db)  # type: ignore[arg-type]

        async def mock_embed_chunks(texts: list[str]) -> list[list[float]]:
            _ = texts
            return [
                [0.0, 1.0],
                [1.0, 0.0],
            ]

        monkeypatch.setattr("app.modules.guardrail.input_guard.embed_chunks", mock_embed_chunks)

        user_id = uuid4()
        skill_id = uuid4()
        _ = await guard.check(query="off-topic query", skill_id=skill_id, user_id=user_id)

        assert len(db.logged) == 1
        _, logged_user_id, logged_session_id, logged_skill_id, logged_result, logged_snippet = db.logged[0]
        assert logged_user_id == user_id
        assert logged_session_id is None
        assert logged_skill_id == skill_id
        assert logged_result == "blocked"
        assert logged_snippet == "off-topic query"

    async def test_query_snippet_truncated_to_120_chars(self, monkeypatch: pytest.MonkeyPatch) -> None:
        db = FakeDB(allowed_topics=["python basics"])
        guard = InputGuardrail(db=db)  # type: ignore[arg-type]

        async def mock_embed_chunks(texts: list[str]) -> list[list[float]]:
            _ = texts
            return [
                [0.0, 1.0],
                [1.0, 0.0],
            ]

        monkeypatch.setattr("app.modules.guardrail.input_guard.embed_chunks", mock_embed_chunks)

        long_query = "x" * 300
        _ = await guard.check(query=long_query, skill_id=uuid4(), user_id=uuid4())

        assert len(db.logged) == 1
        logged_snippet = db.logged[0][5]
        assert isinstance(logged_snippet, str)
        assert len(logged_snippet) == SNIPPET_MAX_LEN
