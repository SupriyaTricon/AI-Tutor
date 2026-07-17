# AI Tutor Agent

Team 3 sub-project of the AI Learning Assistant platform. Provides real-time, grounded Q&A over course material, document summarisation, and skill-level-adapted explanations for employees.

---

## Table of contents

- [Architecture overview](#architecture-overview)
- [Module map](#module-map)
- [Tech stack](#tech-stack)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Environment variables](#environment-variables)
- [Running locally](#running-locally)
- [Running tests](#running-tests)
- [Database migrations](#database-migrations)
- [Commit message standards](#commit-message-standards)
- [Branch naming](#branch-naming)
- [Coding standards](#coding-standards)
- [Pull request guidelines](#pull-request-guidelines)

---

## Architecture overview

```
Employee query
      │
      ▼
Scope guardrail (M2) ──► blocked → polite redirect + log
      │ passed
      ▼
Retrieval (M3) ──► pgvector similarity search (skill-scoped)
      │
      ▼
LLM generation (M4) ──► any OpenAI-compatible provider (GLM/Z.ai default)
      │
      ▼
Output guardrail (M2) ──► PII / drift check
      │
      ▼
Response to employee
```

Full technical specs are in [`docs/architecture.md`](docs/architecture.md).

---

## Module map

| Module | Directory | Owner | Responsibility |
|--------|-----------|-------|----------------|
| M1 — Ingestion pipeline | `app/modules/ingestion/` | Engineer 1 | Parse → chunk → embed → store in pgvector |
| M2 — Scope guardrail | `app/modules/guardrail/` | Engineer 2 | Input topic check + output PII screen |
| M3 — RAG retrieval | `app/modules/retrieval/` | Engineer 3 | pgvector HNSW similarity search |
| M4 — LLM adapter | `app/modules/llm/` | Engineer 4 | Generic OpenAI-compatible adapter, GLM-5.2/Z.ai default |
| M5 — Session & API | `app/modules/session/` | Engineer 5 | LangGraph orchestration, all /tutor/* endpoints |

Each module has its own `README.md` with contract details, inputs/outputs, and module-specific env vars.

---

## Tech stack

| Layer | Choice |
|-------|--------|
| Language | Python 3.11 |
| API framework | FastAPI + Uvicorn |
| Database | PostgreSQL + pgvector (Supabase) |
| DB driver | asyncpg (raw, no ORM) |
| Migrations | Alembic |
| Orchestration | LangGraph |
| Embedding model | BAAI/bge-small-en-v1.5 (384 dims) |
| LLM | Any OpenAI-compatible provider — GLM-5.2 via Z.ai by default (Cohere, OpenAI, Groq, etc. also supported) |
| Package manager | uv |
| Linter/formatter | Ruff |
| Type checker | Mypy |
| Test runner | pytest + pytest-asyncio |

---

## Prerequisites

- Python 3.11
- [uv](https://docs.astral.sh/uv/getting-started/installation/) — install with `curl -LsSf https://astral.sh/uv/install.sh | sh`
- Docker and Docker Compose (for local Postgres)
- Git

---

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/<org>/ai_tutor_agent.git
cd ai_tutor_agent
```

### 2. Create and activate a virtual environment

```bash
uv venv --python 3.11
source .venv/bin/activate        # macOS / Linux
# or
.venv\Scripts\activate           # Windows
```

### 3. Install dependencies

Install all module dependencies at once:

```bash
uv pip install -e ".[all,dev]"
```

Or install only the modules you are working on:

```bash
uv pip install -e ".[ingestion,dev]"   # Engineer 1
uv pip install -e ".[guardrail,dev]"   # Engineer 2
uv pip install -e ".[retrieval,dev]"   # Engineer 3
uv pip install -e ".[llm,dev]"         # Engineer 4
uv pip install -e ".[session,dev]"     # Engineer 5
```

### 4. Set up environment variables

```bash
cp .env.example .env
# Edit .env with your actual values
```

### 5. Install pre-commit hooks

```bash
uv pip install pre-commit
pre-commit install
pre-commit install --hook-type commit-msg
```

---

## Environment variables

All variables are documented in [`.env.example`](.env.example). Required variables:

| Variable | Description |
|----------|-------------|
| `DATABASE_URL_SHARED` | Read-only DSN for the central shared DB |
| `DATABASE_URL_TEAM3` | Read/write DSN for the tutor_agent Supabase DB |
| `LLM_PROVIDER` | LLM provider — any OpenAI-wire-compatible alias (`glm`, `cohere`, `openai`, `groq`, `together`, `fireworks`, `deepseek`, `mistral`, `openrouter`, `perplexity`, `ollama`, `vllm`); see `app/modules/llm/factory.py` |
| `LLM_BASE_URL` | Base URL for the configured provider's OpenAI-compatible endpoint |
| `LLM_API_KEY` | API key for the configured provider |
| `LLM_MODEL` | Model name for the configured provider |
| `LLM_MAX_TOKENS` | Completion token budget (default `4096`) — reasoning-capable models spend part of this on internal chain-of-thought before the visible answer, so too low a value causes frequent truncation |
| `SESSION_MEMORY_TURNS` | Max prior turns fetched into the LLM prompt (default `10`; further capped by `HISTORY_CHAR_BUDGET` in `session/memory.py`) |
| `GUARDRAIL_THRESHOLD` | Cosine similarity floor for topic check, blocks below this (default `0.6`) |
| `TEAM2_API_BASE_URL` / `TEAM2_API_TOKEN` / `TEAM2_API_TIMEOUT_SECONDS` | Team 2 roadmap API — falls back to dummy roadmap data if unreachable |
| `TEAM4_API_BASE_URL` / `TEAM4_API_TIMEOUT_SECONDS` | Team 4 eligibility API — best-effort push, never blocks the caller on failure |
| `HOST` / `PORT` | Address the API server binds to (default `0.0.0.0` / `8000`) — used by `make run` |

---

## Running locally

### Start Postgres (with pgvector)

```bash
make db-up
```

### Run database migrations

```bash
make migrate
```

### Start the API server

```bash
make run
```

The API will be available at `http://localhost:8000`.
Interactive docs at `http://localhost:8000/docs`.

### Useful make commands

```bash
make run          # start API server with hot reload
make test         # run all tests
make test-m1      # run tests for a specific module
make lint         # ruff check + format
make typecheck    # mypy
make db-up        # start postgres via docker compose
make db-down      # stop postgres
make migrate      # run alembic migrations
make migration m="your message"   # create a new migration
```

---

## Running tests

```bash
# All tests
make test

# Single module
make test-m1      # ingestion
make test-m2      # guardrail
make test-m3      # retrieval
make test-m4      # llm
make test-m5      # session

# With coverage
make test-cov

# Single file
pytest tests/ingestion/test_chunker.py -v
```

Tests require a running Postgres instance. Run `make db-up` first.

---

## Database migrations

Migrations are managed with Alembic and apply to the **Team 3 DB only**. Never run migrations against the shared central DB.

```bash
# Apply all pending migrations
make migrate

# Create a new migration
make migration m="add document_chunks table"

# Downgrade one step
alembic downgrade -1
```

---

## Commit message standards

We follow [Conventional Commits](https://www.conventionalcommits.org/).

**Format:** `<type>(<scope>): <subject>`

### Types

| Type | When to use |
|------|-------------|
| `feat` | New functionality |
| `fix` | Bug fix |
| `refactor` | Code change with no behaviour change |
| `test` | Adding or updating tests |
| `docs` | Documentation only |
| `chore` | Tooling, deps, config |

### Scopes

Map to module names: `ingestion` `guardrail` `retrieval` `llm` `session` `core` `migrations` `docs`

### Examples

```
feat(ingestion): add PDF parser with section metadata
fix(guardrail): correct cosine similarity threshold comparison
refactor(llm): extract prompt builder into separate file
test(retrieval): add unit tests for skill_id scoping
docs(session): update README with Postgres memory behaviour
chore: add ruff to pre-commit hooks
feat(llm)!: change LLMAdapter interface — breaks existing adapters
```

### Rules

- Subject is **imperative, lowercase, no period** — "add parser", not "Added parser."
- Breaking changes add `!` after the type/scope
- Keep the subject under 72 characters
- Add a body after a blank line for context if the change is non-obvious

---

## Branch naming

```
feat/m1-pdf-parser
feat/m2-topic-classifier
fix/m3-module-id-filter
fix/m4-glm-timeout-handling
docs/m5-session-readme
chore/setup-pre-commit
migration/add-document-chunks
```

Pattern: `<type>/m<n>-<short-description>` for module work, `<type>/<short-description>` for project-wide changes.

---

## Coding standards

### Style and linting

- **Ruff** handles linting and formatting. Config is in `pyproject.toml`.
- Run `make lint` before every commit (pre-commit also runs this automatically).
- Line length: 100 characters.

### Type annotations

- All public functions and methods must have full type annotations.
- **Mypy strict mode** is enabled. Run `make typecheck` before raising a PR.
- No `Any` without a comment explaining why.

### Async

- All DB calls, HTTP calls, and file I/O must be `async`.
- No blocking calls on the event loop.
- CPU-bound work (e.g. embedding generation) must run via `asyncio.to_thread()`.

### Module boundaries

- No raw `dict` crossing module boundaries — use typed Pydantic models or dataclasses.
- Each module has its own `schemas.py` for its request/response types.
- Modules must not import from each other directly. Cross-module communication goes through the interfaces defined in `schemas.py`.

### Database

- Raw `asyncpg` only — no ORM.
- All queries are parameterised. No f-string SQL.
- DB connections come from `core/dependencies.py` via FastAPI `Depends`.

### Secrets

- No hardcoded secrets, credentials, or URLs anywhere in the codebase.
- All config comes from `core/config.py` via `pydantic-settings`.
- The `.env` file is gitignored. Pre-commit will block any attempt to commit it.

### Logging

- Use Python's standard `logging` module with plain text format.
- Log at `INFO` for normal operations, `WARNING` for recoverable issues, `ERROR` for failures.
- Never log sensitive data — no API keys, no query content in production logs.

---

## Pull request guidelines

- **Minimum 1 reviewer** from the team before merging.
- PR must pass: `make lint`, `make typecheck`, `make test`.
- **Squash merge** to keep main history clean.
- PR title must follow the commit message format above.
- Keep PRs focused — one module, one concern. Avoid mixing module work with tooling changes.
- Update the module's `README.md` if the public interface or behaviour changes.
