# M1 — Ingestion Pipeline

**Owner:** Engineer 1

Handles document upload, parsing, chunking, embedding, and storage into the pgvector knowledge base.

## Responsibility

Takes a raw PDF or DOCX file, processes it end-to-end, and stores the resulting chunks and embeddings in `document_chunks`. Exposes a status endpoint so callers can poll until ingestion is complete.

## Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/tutor/documents` | Upload a document for a module |
| `GET` | `/tutor/documents/{doc_id}/status` | Poll ingestion status |

## Pipeline steps

```
raw bytes
    → parse (pymupdf / python-docx)
    → chunk (RecursiveCharacterTextSplitter, 500 tokens, 50 overlap)
    → embed (bge-small-en-v1.5, 384 dims, normalised)
    → insert into document_chunks
    → set status = ready
```

## Inputs

- `file`: multipart upload (PDF or DOCX)
- `module_id`: UUID of the module this document belongs to

## Outputs

- `UploadDocumentResponse`: `{doc_id, status}`
- `DocumentStatusResponse`: `{doc_id, status}` where status is `pending | indexing | ready | failed`

## Key design constraints

- Ingestion runs as a FastAPI `BackgroundTask` — the upload endpoint returns `202 Accepted` immediately.
- The embedder (`embedder.py`) is the **shared singleton** imported by M3 retrieval. Do not instantiate a second model — it is large (~90 MB) and would double memory usage.
- `module_id` must be stored on every `document_chunk` row (not just on `documents`) to enable the scoped retrieval query in M3.

## Env vars

None specific to this module. Uses `DATABASE_URL_TEAM3` from core config.

## Testing

```bash
make test-m1
```

Tests live in `tests/ingestion/`. Key things to test:
- `chunker.py`: overlap behaviour, section metadata preservation
- `parser.py`: text extraction for both PDF and DOCX
- `embedder.py`: correct output shape (n × 384) and normalisation
- `service.py`: status transitions (pending → indexing → ready / failed)
