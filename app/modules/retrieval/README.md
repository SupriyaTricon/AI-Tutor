# M3 — RAG Retrieval

**Owner:** Engineer 3

Handles pgvector HNSW similarity search to fetch the most relevant knowledge-base chunks for a given query, always scoped to the employee's current module.

## Responsibility

- Embed the incoming query using the shared `bge-small-en-v1.5` model.
- Run a parameterised pgvector cosine similarity query with a mandatory `WHERE module_id = $2` clause.
- Return a typed list of `RetrievedChunk` objects consumed by M5 to build the LLM prompt.
- Optionally rerank results with a cross-encoder (disabled by default).

## Interface consumed by M5

```python
from app.modules.retrieval.service import RetrievalService
from app.modules.retrieval.schemas import RetrievedChunk
```

## Key design constraints

- `module_id` scoping in the SQL query is the **retrieval guardrail**. It must never be optional or removed — there is no other mechanism preventing cross-module data leakage at this layer.
- The embedder is the **same singleton** from `app/modules/ingestion/embedder.py`.
- If the returned chunk list is empty, the session service sets `grounded=False` on the message — this is expected behaviour, not an error.

## Env vars

None specific to this module.

## Testing

```bash
make test-m3
```

Key things to test: module_id filter prevents cross-module leakage, top-k is respected, empty result on no matching chunks, similarity scores are in [0, 1].
