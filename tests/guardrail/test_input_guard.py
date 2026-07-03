"""Tests for the input scope guardrail (M2)."""
import pytest


class TestInputGuardrail:
    def test_in_scope_query_passes(self) -> None:
        pytest.skip("Not yet implemented")

    def test_out_of_scope_query_blocked(self) -> None:
        pytest.skip("Not yet implemented")

    def test_no_allowed_topics_passes_through(self) -> None:
        pytest.skip("Not yet implemented")

    def test_blocked_query_is_logged(self) -> None:
        pytest.skip("Not yet implemented")

    def test_query_snippet_truncated_to_120_chars(self) -> None:
        pytest.skip("Not yet implemented")
