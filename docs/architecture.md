# Architecture

See the full technical specification PDFs for detailed diagrams and rationale.

## Summary

The AI Tutor Agent is a FastAPI service with five internal modules wired together via a LangGraph state machine (M5). Every employee query flows through:

1. **Input guardrail (M2)** — blocked queries never reach the DB or LLM.
2. **Retrieval (M3)** — pgvector HNSW search, always scoped to the employee's module.
3. **LLM generation (M4)** — GLM-5.2 via pluggable adapter, prompt includes retrieved chunks and skill level.
4. **Output guardrail (M2)** — PII screen before response reaches the employee.

## DB split

| DB | Owner | Access |
|----|-------|--------|
| Shared / central | Platform team | Team 3: read-only |
| tutor_agent (Supabase) | Team 3 | Full read/write |

## Decision log

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Session cache | Postgres (no Redis) | Sufficient at MVP scale; reduces infra |
| Embedding model | BAAI/bge-small-en-v1.5 | 384 dims fits Supabase 500 MB free tier |
| LLM | GLM-5.2 via Z.ai hosted API | No self-hosting overhead for MVP |
| ORM | None — raw asyncpg | Performance; team comfortable with SQL |
| Python | 3.11 | Stable, wide library support |
| Package manager | uv | Fast installs, lockfile support |
