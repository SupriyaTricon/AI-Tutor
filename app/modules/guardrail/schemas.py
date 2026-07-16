from dataclasses import dataclass


@dataclass
class GuardrailCheckResult:
    passed: bool
    reason: str | None = None
    check_type: str | None = None  # input_scope | output_scope | pii
