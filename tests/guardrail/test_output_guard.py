"""Tests for output guardrail PII screening."""
from uuid import uuid4

from app.modules.guardrail.output_guard import OutputGuardrail


class TestOutputGuardrail:
    def test_safe_response_passes(self) -> None:
        guard = OutputGuardrail()

        result = guard.check(
            response="Here is a concept summary with no personal data.",
            skill_id=uuid4(),
        )

        assert result.passed is True
        assert result.check_type == "output_scope"

    def test_email_is_blocked(self) -> None:
        guard = OutputGuardrail()

        result = guard.check(
            response="You can contact me at test.user@example.com for details.",
            skill_id=uuid4(),
        )

        assert result.passed is False
        assert result.check_type == "output_scope"
        assert result.reason is not None
        assert "email" in result.reason
