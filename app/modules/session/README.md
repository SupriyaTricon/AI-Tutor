# M5 — Session, Memory & API Layer

**Owner:** Engineer 5

Owns all `/tutor/*` endpoints, the LangGraph orchestration graph that sequences M2 → M3 → M4, and Postgres-backed conversation memory.

## Responsibility

- `router.py` — all HTTP endpoints: create session, send message, get history, post feedback.
- `service.py` — LangGraph `TutorState` graph connecting the guardrail, retrieval, and LLM nodes.
- `memory.py` — reads recent conversation history from Postgres and persists new messages.

## LangGraph node sequence

```
guard node (M2)
    │
    ├── blocked → BLOCKED_RESPONSE → END
    │
    └── passed
          │
       retrieve node (M3)
          │
       generate node (M4)
          │
         END
```

## Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/tutor/sessions` | Create a new session |
| `POST` | `/tutor/sessions/{id}/messages` | Send a message, get a response |
| `GET` | `/tutor/sessions/{id}/history` | Fetch conversation history |
| `POST` | `/tutor/sessions/{id}/feedback` | Rate an assistant response |

## Key design constraints

- Session creation must verify `employee_modules` in the shared DB before inserting — employees cannot self-assign modules.
- Only one `active` session per `(employee_id, module_id)` — enforced by a partial unique index in the DB.
- `memory.py` reads directly from Postgres (no Redis for MVP). Fetch the last `SESSION_MEMORY_TURNS` messages ordered by `created_at DESC`, then reverse to chronological order before passing to the prompt builder.
- Every assistant message must be persisted with `model_version`, `prompt_version`, `grounded`, and `guardrail_passed` set correctly.

## Env vars

| Variable | Description |
|----------|-------------|
| `SESSION_MEMORY_TURNS` | Number of recent turns included in LLM context (default `10`) |

## Testing

```bash
make test-m5
```

Key things to test: session creation blocks unassigned modules, duplicate active sessions are rejected, blocked queries return the redirect message without calling the LLM, messages are persisted with correct metadata.
