"""Tests for Postgres-backed session memory (M5)."""
import uuid

import pytest

from app.modules.session.memory import HISTORY_CHAR_BUDGET, SessionMemory


class TestSessionMemory:
    def test_get_history_returns_last_n_turns(self) -> None:
        pytest.skip("Not yet implemented")

    def test_get_history_returns_chronological_order(self) -> None:
        pytest.skip("Not yet implemented")

    def test_get_history_empty_on_new_session(self) -> None:
        pytest.skip("Not yet implemented")

    def test_save_message_persists_all_fields(self) -> None:
        pytest.skip("Not yet implemented")


class TestHistoryCharBudget:
    """Regression coverage: verbose replies must not make the LLM prompt grow
    unbounded turn over turn — this compounding growth is what pushed a
    reasoning-capable model into exhausting its token budget on internal
    'thinking' and leaking the raw chain-of-thought into the visible answer."""

    @pytest.mark.asyncio
    async def test_get_history_trims_to_char_budget_keeping_most_recent(self, db_conn) -> None:
        skill_id = uuid.uuid4()
        user_id = uuid.uuid4()
        ctx_row = await db_conn.fetchrow(
            """
            INSERT INTO skill_contexts (
                skill_id, user_id, skill_name, target_role, allowed_topics, skill_level
            )
            VALUES ($1, $2, 'Test Skill', 'Test Role', ARRAY[]::text[], 'beginner')
            RETURNING id
            """,
            skill_id,
            user_id,
        )
        session_row = await db_conn.fetchrow(
            """
            INSERT INTO sessions (user_id, skill_id, skill_context_id, status)
            VALUES ($1, $2, $3, 'active')
            RETURNING id
            """,
            user_id,
            skill_id,
            ctx_row["id"],
        )
        session_id = session_row["id"]

        memory = SessionMemory(db_conn)
        big_chunk = "x" * HISTORY_CHAR_BUDGET
        await memory.save_message(session_id, "user", "first question (oldest)")
        await memory.save_message(session_id, "assistant", big_chunk)
        await memory.save_message(session_id, "user", "second question (most recent)")

        history = await memory.get_history(session_id)
        contents = [h["content"] for h in history]

        assert "second question (most recent)" in contents
        assert "first question (oldest)" not in contents
        assert sum(len(c) for c in contents) <= HISTORY_CHAR_BUDGET + len(
            "second question (most recent)"
        )
