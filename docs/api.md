# API Reference

Base URL: `http://localhost:8000`
Interactive docs: `http://localhost:8000/docs`

All endpoints under `/tutor/*` require a `Bearer` token in the `Authorization` header.

---

## Ingestion (M1)

### Upload a document

```
POST /tutor/documents
Content-Type: multipart/form-data

Query params:
  module_id  string  required  UUID of the module this document belongs to

Body:
  file  File  required  PDF or DOCX

Response 202:
  { "doc_id": "uuid", "status": "indexing" }
```

### Poll ingestion status

```
GET /tutor/documents/{doc_id}/status

Response 200:
  { "doc_id": "uuid", "status": "pending|indexing|ready|failed" }
```

---

## Sessions (M5)

### Create a session

```
POST /tutor/sessions
Content-Type: application/json

Body:
  { "module_id": "uuid", "document_id": "uuid (optional)" }

Response 201:
  { "session_id": "uuid" }

Error 403: Module not assigned to this employee
```

### Send a message

```
POST /tutor/sessions/{session_id}/messages
Content-Type: application/json

Body:
  { "message": "Explain what a vector embedding is" }

Response 200:
  {
    "response": "A vector embedding is...",
    "grounded": true,
    "sources": [
      { "chunk_id": "...", "doc_id": "...", "section_title": "...", "page_number": 4 }
    ]
  }
```

### Get session history

```
GET /tutor/sessions/{session_id}/history

Response 200:
  {
    "session_id": "uuid",
    "messages": [
      { "role": "user", "content": "..." },
      { "role": "assistant", "content": "..." }
    ]
  }
```

### Submit feedback

```
POST /tutor/sessions/{session_id}/feedback?message_id={message_id}
Content-Type: application/json

Body:
  { "rating": "up|down", "comment": "optional free text" }

Response 200:
  { "status": "recorded" }
```

---

## Health

```
GET /health

Response 200:
  { "status": "ok" }
```
