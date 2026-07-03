"""
Output scope guardrail — screens generated responses for PII before returning.
"""
import logging
import re

from app.modules.guardrail.schemas import GuardrailCheckResult

logger = logging.getLogger(__name__)

_PII_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z]{2,}\b", re.I),
    re.compile(r"\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b"),
]


class OutputGuardrail:
    def check(self, response: str, module_id: str) -> GuardrailCheckResult:
        """
        Screen a generated response for PII patterns.

        TODO: add more PII pattern types as needed
        TODO: optional LLM-based scope drift check for high-stakes modules
        """
        for pattern in _PII_PATTERNS:
            if pattern.search(response):
                logger.warning("PII pattern detected for module %s", module_id)
                return GuardrailCheckResult(
                    passed=False,
                    reason="PII detected in response",
                    check_type="pii",
                )
        return GuardrailCheckResult(passed=True, check_type="output_scope")
