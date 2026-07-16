"""
Output scope guardrail — screens generated responses for PII before returning.
"""
import re
from uuid import UUID

from app.modules.guardrail.schemas import GuardrailCheckResult

_PII_PATTERNS: dict[str, re.Pattern[str]] = {
    "email": re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"),
    "phone": re.compile(r"\b(?:\+?\d{1,3}[ -]?)?(?:\(?\d{3}\)?[ -]?)\d{3}[ -]?\d{4}\b"),
    "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "credit_card": re.compile(r"\b(?:\d[ -]*?){13,19}\b"),
}

class OutputGuardrail:
    def check(self, response: str, skill_id: UUID) -> GuardrailCheckResult:
        """
        Screen a generated response for PII patterns.

        TODO: add more PII pattern types as needed
        TODO: optional LLM-based scope drift check for high-stakes skills
        """
        _ = skill_id  # reserved for potential skill-specific policies

        for pii_type, pattern in _PII_PATTERNS.items():
            if pattern.search(response):
                return GuardrailCheckResult(
                    passed=False,
                    reason=f"Detected potential {pii_type.replace('_', ' ')} in model output",
                    check_type="output_scope",
                )

        return GuardrailCheckResult(passed=True, check_type="output_scope")
