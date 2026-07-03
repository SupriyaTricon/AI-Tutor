# M2 — Scope Guardrail

**Owner:** Engineer 2

Enforces that the tutor only answers questions within the scope of the employee's assigned module. Runs twice per request: before retrieval (input) and after generation (output).

## Responsibility

- `input_guard.py` — embeds the query and compares it against the module's `allowed_topics`. Blocks off-topic queries before any LLM call or DB read.
- `output_guard.py` — screens the generated response for PII patterns before it reaches the employee.

## Interfaces consumed by M5

```python
from app.modules.guardrail.input_guard import InputGuardrail
from app.modules.guardrail.output_guard import OutputGuardrail
from app.modules.guardrail.schemas import GuardrailCheckResult
```

## Key design constraints

- Blocked queries must be written to `guardrail_logs` with a snippet truncated to ≤120 chars — never the full query.
- The embedder is the **same singleton** from `app/modules/ingestion/embedder.py`. Do not load a second model instance.
- `GUARDRAIL_THRESHOLD` comes from `app.core.config.settings` — never hardcoded.
- A module with no `allowed_topics` defined must pass through without blocking.

## Env vars

| Variable | Description |
|----------|-------------|
| `GUARDRAIL_THRESHOLD` | Cosine similarity cutoff for topic check (default `0.35`) |

## Testing

```bash
make test-m2
```

Key things to test: in-scope queries pass, out-of-scope queries are blocked and logged, PII in output is caught, modules with empty `allowed_topics` pass through.
