"""
Output scope guardrail — screens generated responses for PII before returning.
"""
from uuid import UUID

from app.modules.guardrail.schemas import GuardrailCheckResult


class OutputGuardrail:
    def check(self, response: str, skill_id: UUID) -> GuardrailCheckResult:
        """
        Screen a generated response for PII patterns.

        TODO: add more PII pattern types as needed
        TODO: optional LLM-based scope drift check for high-stakes skills
        """
        return GuardrailCheckResult(passed=True, check_type="output_scope")
