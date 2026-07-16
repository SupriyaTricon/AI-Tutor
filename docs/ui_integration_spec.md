# AI Tutor — UI Integration Spec

Purpose: everything needed to build the "AI Tutor" module's UI inside the multi-team
platform shell. Scoped to endpoints the UI actually calls — Team 5's analytics
endpoints and Team 4's `POST /tutor/hooks/quiz-result` webhook are excluded; neither
is called by any frontend (analytics is consumed by Team 5's own service, and the
quiz-result webhook is Team 4 → us, server-to-server).

Base URL: `http://localhost:8000/api/v1` in local dev (confirm the deployed base URL
before go-live — everything below is written relative to it, e.g. `/tutor/roadmaps`
means `{BASE_URL}/tutor/roadmaps`).

---

## 1. Integration assumptions (read this first)

- **No bearer-token auth.** Every endpoint takes `user_id` as an explicit parameter —
  query param on GET requests, body field on POST requests. There is nothing to
  attach to an `Authorization` header.
- **The shell app owns `user_id`.** The AI Tutor module does not log the user in
  itself — it reads `user_id` from whatever global/shared app state the platform
  shell already has after the user authenticates, and attaches it to every request
  below. If that value is ever missing/undefined, no AI Tutor call can succeed —
  treat it as a hard precondition for mounting this module, not a per-request
  concern.
- **All IDs are opaque strings on the wire.** `session_id`, `message_id`, and
  `document_id` are returned as strings (e.g. `"14"`) even though they're integers
  internally. Never parse or do arithmetic on them client-side — just pass them back
  verbatim in later calls. `skill_id` and `roadmap_id` are proper UUID strings.
- **Error shape is `{ "detail": "..." }` — there is no `error_code` field**, despite
  older docs suggesting one. Two shapes you'll actually see:
  - Most errors (400/403/404/409/413/415/500/502): `{ "detail": "human-readable string" }`
  - 422 (FastAPI's own request-validation errors, e.g. a missing required query
    param): `{ "detail": [{ "type": "...", "loc": [...], "msg": "...", "input": ... }] }`
    — an **array**, not a string. Handle both shapes; don't assume `detail` is
    always a string.
  - Build error handling off HTTP status code primarily, and treat `detail` as
    "safe to show the user only when it's a string" — array-shaped 422 payloads are
    developer-facing validation errors, not user-facing copy.
- **Markdown-rendered content.** Assistant `content`/`response` strings contain
  Markdown (headers, tables, bold, code fences) — render through a Markdown
  component, don't dump as plain text.
- **Polling, not websockets.** Nothing here streams. Document ingestion status is
  polled; there is no live-typing/streaming token endpoint in this contract.

---

## 2. Application shell wireframe

The AI Tutor module is one tab in a multi-team platform shell with a persistent
left-hand module switcher:

```
┌──────────────┬──────────────────────────────────────────────────────────────┐
│  PLATFORM    │                                                              │
│──────────────│                                                              │
│ 👤 Skill      │                                                              │
│    Profiler  │                                                              │
│              │                                                              │
│ 🗺️  Recomm-   │                    (content area — changes per              │
│    endation  │                     selected module in left nav)            │
│              │                                                              │
│ 💬 AI Tutor  │◄─── active/selected                                          │
│              │                                                              │
│ 📝 Assessment │                                                              │
│    & Quiz    │                                                              │
│              │                                                              │
│ 📊 Analytics  │                                                              │
│    Dashboard │                                                              │
└──────────────┴──────────────────────────────────────────────────────────────┘
```

When **AI Tutor** is selected, the content area becomes a 3-column layout that
persists as one screen — roadmap/session navigation on the left, chat on the right.
Nothing here is a full page navigation; selecting a roadmap or a session swaps
content within this same screen.

```
┌──────────────┬────────────────────────┬────────────────────────────────────┐
│  PLATFORM    │   AI TUTOR: ROADMAPS   │         CHAT WINDOW                │
│  NAV (§2)    │   & SESSIONS (§3)      │            (§4)                    │
│              │                        │                                    │
│ ...          │  [Roadmap dropdown ▾]  │  <selected session's conversation> │
│ 💬 AI Tutor  │  ───────────────────   │                                    │
│  (active)    │  Sessions              │                                    │
│ ...          │   • Session A          │                                    │
│              │   • Session B          │                                    │
│              │  [+ New session]        │                                    │
└──────────────┴────────────────────────┴────────────────────────────────────┘
```

---

## 3. Roadmap dropdown + session list (middle column)

### 3a. Wireframe

```
┌────────────────────────────────┐
│ Roadmap                        │
│ ┌─────────────────────────────┐│
│ │ System Design            ▾  ││  ← dropdown, GET /tutor/roadmaps
│ └─────────────────────────────┘│
│  Target role: AI Engineer      │
│  Level: Beginner · 12 weeks    │
│  ● Active session               │  ← shown if has_active_session
│                                 │
│  [ Mark roadmap complete ]      │  ← POST /tutor/roadmaps/{skill_id}/complete
│  [ 📎 Course material (3) ]     │  ← opens document panel (§5)
│─────────────────────────────────│
│ Sessions                       │
│ ┌─────────────────────────────┐│
│ │ 🟢 Intro to Transformers    ││  ← GET /tutor/sessions?skill_id=
│ │ "Can you explain..."        ││
│ │ 14 msgs · 2h ago             ││
│ ├─────────────────────────────┤│
│ │ ⚪ Load balancing basics     ││
│ │ "What is round robin..."    ││
│ │ 6 msgs · 3d ago               ││
│ └─────────────────────────────┘│
│                                 │
│  [ + New session ]              │
└─────────────────────────────────┘
```

### 3b. Data flow

1. On module mount: `GET /tutor/roadmaps?user_id=` → populate the dropdown. Each
   item is one skill/roadmap. Default-select the first item, or the one with
   `has_active_session: true` if any, or restore the user's last-viewed roadmap
   from local UI state if you persist that.
2. On dropdown change: `GET /tutor/sessions?user_id=&skill_id=<selected skill_id>`
   → populate the session list. Empty list is a normal, expected state (brand-new
   roadmap, no sessions yet) — show an empty state with a prominent
   "+ New session" call to action, not an error.
3. `[+ New session]` → `POST /tutor/sessions` with `{user_id, skill_id}`. This is
   **idempotent**: if the user already has an active session for this skill, it
   returns the *existing* session (HTTP 200) instead of creating a duplicate — so
   this button always works even if the roadmap already shows an active session; no
   need to disable it. Whatever `session_id` comes back, immediately select it and
   load the chat window (§4).
4. Selecting a session row loads its full history into the chat window (§4) —
   `GET /tutor/sessions/{session_id}/messages`.
5. Session list rows: `title` may be `null` (brand-new session with no user message
   yet — fall back to showing `skill_name` or "New session"). `last_activity` is an
   ISO timestamp — render as relative time ("2h ago"). `status` is `"active"` or
   `"ended"` — nothing in this contract currently lets a user end a session from the
   UI (no such endpoint exists yet), so in practice you'll mostly see `"active"`.

---

## 4. Chat window (main/right column)

### 4a. Wireframe

```
┌──────────────────────────────────────────────────────────────────┐
│  Intro to Transformers · System Design                           │
├──────────────────────────────────────────────────────────────────┤
│                                                                    │
│  🤖 Hi! I'm your AI tutor for System Design. Ask me anything...   │
│                                                                    │
│                                       Can you explain attention  🧑 │
│                                       mechanisms?                 │
│                                                                    │
│  🤖 Attention mechanisms allow a model to focus on different      │
│     parts of the input...                                         │
│     ┌──────────────────────────────┐                             │
│     │ 📄 Transformer Architecture   │ ← source chip(s), only       │
│     │    Guide · Self-Attention ·   │   when grounded=true         │
│     │    p.12                       │                             │
│     └──────────────────────────────┘                             │
│     👍 👎                                    ← feedback, this msg   │
│                                                                    │
│  🤖 ⚠ I can only help with questions related to your current      │
│     learning topic. Please ask something about System Design.     │
│     (rendered as a distinct/muted style — blocked=true)            │
│                                                                    │
│  ─────────────────────────────────────────────────────────────    │
│  💡 Suggestions: [What is MCP?] [Explain RAG in 2 min] [...]      │
│                                                                    │
│  ┌──────────────────────────────────────────────────────┬──────┐ │
│  │ Type your question...                                │  📎  │ │
│  └──────────────────────────────────────────────────────┴──────┘ │
│                                                          [ Send ] │
└──────────────────────────────────────────────────────────────────┘
```

### 4b. Data flow

1. On session select: `GET /tutor/sessions/{session_id}/messages?user_id=` →
   render every message in order (already chronological, oldest first). Support
   `limit`/`offset` if you want incremental/"load earlier" pagination — `pagination.has_more`
   tells you if there's more to fetch.
2. Message roles: `"user"`, `"assistant"`, and occasionally **`"system"`** — the
   latter is injected server-side (e.g. Team 4 telling us the learner failed a
   quiz) and is not something the user ever sent. Render system messages distinctly
   (e.g. a small centered pill: "Focus area updated: SQL joins, GROUP BY") — never
   as a chat bubble attributed to the user.
3. For `"user"` role messages: `grounded` and `sources` are always `null`/`[]` —
   they're only meaningful for assistant replies. Don't render feedback icons or
   citation chips on user bubbles.
4. Sending a message: `POST /tutor/sessions/{session_id}/messages` with
   `{user_id, message}`. Optimistically render the user's bubble immediately, show
   a typing/loading indicator, then render the response. This call runs the full
   guardrail → retrieval → LLM → guardrail pipeline server-side, so expect
   multi-second latency — don't set an aggressive client timeout (a few seconds is
   normal; large uploaded documents / verbose reasoning can push this higher).
5. Response fields to render:
   - `grounded: true` + non-empty `sources` → show citation chips (`document_title`,
     `section_title`, `page_number` — any of the latter two may be `null`, omit
     gracefully). Consider a small "📚 Grounded in your material" indicator.
   - `grounded: false` → still render `response` normally (it's a real, helpful
     answer using general knowledge) — it will typically end with an inline
     Markdown disclaimer sentence the backend already appends; you don't need to
     add your own "not grounded" banner on top of it, just render the Markdown.
   - `blocked: true` → the question was out-of-scope for this skill. `response`
     is a ready-to-display redirect message and `blocked_reason` is a short
     internal-facing string (safe to show, but written more for debugging than
     polished UX — consider a distinct visual style, e.g. muted/warning, rather
     than a normal assistant bubble). `sources` will be empty.
   - Every message (user and assistant) gets a `message_id` — keep it, it's needed
     for feedback.
6. Feedback: 👍/👎 icons under **assistant** messages only. On click,
   `POST /tutor/sessions/{session_id}/feedback` with
   `{user_id, message_id, rating: "up"|"down", comment?}`. One rating per message —
   clicking the other icon after already rating just resubmits and overwrites (no
   need to "unrate" first). Optimistically toggle the icon state; the call rarely
   fails but if it does (404 = message/session mismatch), revert the toggle.
7. Suggestions: `GET /tutor/sessions/{session_id}/suggestions?user_id=` → up to 4
   short prompt strings. Show as clickable pills — clicking one just populates
   (or directly sends) that text as the next message via the same send flow in
   step 4. Good default trigger: show them when the session has few/no messages
   yet, and optionally refresh them after each assistant reply.
8. `[📎]` attach icon in the composer opens the document panel (§5) rather than
   attaching inline — course material is scoped to the *roadmap* (skill), not to
   one message or session.

---

## 5. Course material / document panel

A side panel or modal, opened from the `[📎 Course material]` button in the middle
column (§3) or the composer's attach icon (§4). Scoped to whichever skill/roadmap is
currently selected — always pass that `skill_id`.

### 5a. Wireframe

```
┌──────────────────────────────────────┐
│  Course Material · System Design   ✕ │
├──────────────────────────────────────┤
│  📄 transformer_guide.pdf             │
│     ready · 42 pages                  │
│                                        │
│  📄 attention_notes.pdf               │
│     ⏳ indexing...                     │
│                                        │
│  📄 corrupted_scan.pdf                │
│     ❌ failed                          │
│                                        │
│  ┌──────────────────────────────────┐ │
│  │   Drop a PDF or DOCX here, or     │ │
│  │        [ Browse files ]           │ │
│  │     max 10 MB · PDF/DOCX only     │ │
│  └──────────────────────────────────┘ │
└────────────────────────────────────────┘
```

### 5b. Data flow

1. On open: `GET /tutor/documents?user_id=&skill_id=` → list existing documents
   with their `status` (`pending` → `indexing` → `ready` | `failed`).
2. Upload: `POST /tutor/documents` as **multipart/form-data** (not JSON) with
   fields `user_id`, `skill_id`, `file`. Client-side, pre-validate extension
   (`.pdf`/`.docx`) and size (10 MB) before sending — the server also enforces both
   (415 / 413) but failing fast is better UX for obviously-wrong files.
3. Response is `202` with `status: "indexing"` immediately — ingestion runs in the
   background. Start polling `GET /tutor/documents/{document_id}/status` (every
   2–3s is reasonable) until `status` is `"ready"` or `"failed"`; stop polling at
   either terminal state. Show a progress/spinner state in between. `chunk_count`
   in the status response can double as a rough "how much was extracted" signal
   once ready (0 chunks on a "ready" doc is unusual but not an error — e.g. a
   scanned image PDF with no extractable text).
4. Newly uploaded documents only affect *future* messages in that skill — there's
   no need to refresh/reload an already-open chat session; the next question asked
   will pick up newly-indexed material automatically once status is `"ready"`.

---

## 6. Roadmap completion

`[Mark roadmap complete]` in §3 → `POST /tutor/roadmaps/{skill_id}/complete` with
`{user_id}`. This is a one-shot, user-initiated action (not automatic) — it pushes a
completion record to Team 4's eligibility system.

- Response: `{ status: "completed", eligibility_pushed: bool }`. `eligibility_pushed`
  can legitimately be `false` if Team 4's service was unreachable — this is
  best-effort on the backend and does **not** mean the action failed. Show a single
  "Roadmap marked complete" confirmation regardless of that flag; don't surface
  `eligibility_pushed` to the end user (it's an internal signal, not something the
  learner can act on) or retry automatically on `false`.
- There's no corresponding "un-complete" action, and calling this endpoint again
  for the same roadmap sends another completion push (Team 4 creates a new record
  every time, never deduplicates) — so this should be a deliberate, probably
  confirm-before-firing action ("Are you sure you're done with this roadmap?"), not
  a casual toggle.
- 404 means no roadmap has been synced for that skill yet (no session ever
  started) — shouldn't be reachable from the UI in practice since the button only
  appears once a roadmap is loaded, but handle it as "try starting a session
  first" if it somehow occurs.

---

## 7. Full endpoint reference

All request bodies are JSON (`Content-Type: application/json`) except document
upload, which is multipart.

### GET /tutor/roadmaps
Dropdown data source (§3).

| | |
|---|---|
| Query | `user_id` (uuid, required) |
| 200 | `{ user_id, roadmaps: RoadmapItem[] }` |
| 404 | user has no skills assigned in the shared platform (Team 1) |

`RoadmapItem`:
```json
{
  "skill_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "skill_name": "System Design",
  "target_role": "AI Engineer",
  "skill_level": "beginner",
  "roadmap_id": "a9d8bb22-f0d2-40bb-bb2e-89762324847e",
  "total_weeks": 12,
  "has_active_session": true,
  "last_activity": "2026-07-08T14:30:00Z"
}
```
`target_role`, `roadmap_id`, `last_activity` may be `null`.

---

### POST /tutor/sessions
Create-or-resume a session for a roadmap (§3b step 3).

| | |
|---|---|
| Body | `{ user_id, skill_id }` |
| 201 | new session created |
| 200 | existing active session resumed (idempotent) |
| 403 | skill not assigned to this user |
| 404 | skill context not yet synced (transient — retry once) |

Response (`CreateSessionResponse`, same shape for both 200 and 201):
```json
{
  "session_id": "14",
  "user_id": "550e8400-e29b-41d4-a716-446655440000",
  "skill_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "skill_name": "System Design",
  "skill_level": "beginner",
  "target_role": "AI Engineer",
  "status": "active",
  "created_at": "2026-07-09T10:00:00Z",
  "welcome_message": "Hi! I'm your AI tutor for System Design...",
  "message_count": null
}
```
`welcome_message` is only populated on first creation (`null` on resume);
`message_count` is only populated on resume (`null` on first creation). Both are
safe to treat as "may or may not be present" — don't rely on one to detect
new-vs-resumed, use the HTTP status code (201 vs 200) for that instead.

---

### GET /tutor/sessions
Session list for a roadmap (§3b step 2).

| | |
|---|---|
| Query | `user_id` (required), `skill_id` (optional), `roadmap_id` (optional), `status` (optional: `active`\|`ended`\|`all`, default `all`), `limit` (default 20, max 50), `offset` (default 0) |
| 200 | `{ user_id, sessions: SessionSummary[], pagination }` |
| 400 | invalid `status` value |

Pass `skill_id` for the normal "sessions under this roadmap" view. `roadmap_id` is
an alternative filter (matches `skill_contexts.roadmap_id`, which is refreshed on
every Team 2 sync) — prefer `skill_id` for the UI's roadmap-selector flow; it's the
stable identifier.

`SessionSummary`:
```json
{
  "session_id": "14",
  "skill_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "skill_name": "System Design",
  "title": "Intro to Transformers",
  "last_message_preview": "Can you explain attention mechanisms?",
  "message_count": 14,
  "status": "active",
  "last_activity": "2026-07-09T12:30:00Z",
  "created_at": "2026-07-07T10:00:00Z"
}
```
`title` and `last_message_preview` may be `null` (session has no user messages yet).

`pagination`: `{ limit, offset, total, has_more }` — same shape reused across every
paginated endpoint in this doc.

---

### POST /tutor/sessions/{session_id}/messages
Send a message; the core chat turn (§4b step 4).

| | |
|---|---|
| Path | `session_id` |
| Body | `{ user_id, message }` |
| 200 | response generated (check `blocked` field — 200 either way) |
| 403 | `user_id` doesn't own this session |
| 404 | session not found |
| 409 | session is not active (ended/expired) |
| 502 | LLM provider error — rare, but design for it (show a retry affordance) |

Response (`SendMessageResponse`):
```json
{
  "message_id": "1042",
  "response": "Attention mechanisms allow a model to focus on...",
  "grounded": true,
  "sources": [
    {
      "chunk_id": "88:3",
      "document_id": "88",
      "document_title": "Transformer Architecture Guide",
      "section_title": "Self-Attention",
      "page_number": 12
    }
  ],
  "skill_level_used": "beginner",
  "model_version": "command-a-03-2025",
  "created_at": "2026-07-09T12:31:00Z",
  "blocked": false,
  "blocked_reason": null
}
```
Blocked example:
```json
{
  "message_id": "1043",
  "response": "I can only help with questions related to your current learning topic. Please ask something about System Design.",
  "grounded": false,
  "sources": [],
  "skill_level_used": "beginner",
  "model_version": "",
  "created_at": "2026-07-09T12:32:00Z",
  "blocked": true,
  "blocked_reason": "Query appears out of scope for this skill (similarity=0.120, threshold=0.350)"
}
```

---

### GET /tutor/sessions/{session_id}/messages
Full history for a session (§4b step 1).

| | |
|---|---|
| Path | `session_id` |
| Query | `user_id` (required), `limit` (default 50), `offset` (default 0) |
| 200 | `{ session_id, skill_name, messages: MessageItem[], pagination }` |
| 403 | `user_id` doesn't own this session |
| 404 | session not found |

`MessageItem`:
```json
{
  "message_id": "1001",
  "role": "assistant",
  "content": "Hi! I'm your AI tutor...",
  "grounded": false,
  "sources": [],
  "created_at": "2026-07-07T10:00:00Z"
}
```
`role` is `"user"` | `"assistant"` | `"system"`. `grounded`/`sources` are `null`/`[]`
for non-assistant roles (see §4b step 3).

---

### POST /tutor/sessions/{session_id}/feedback
Thumbs up/down (§4b step 6).

| | |
|---|---|
| Path | `session_id` |
| Body | `{ user_id, message_id, rating: "up"\|"down", comment? }` |
| 200 | `{ "status": "recorded" }` |
| 400 | `rating` not `"up"`/`"down"` |
| 404 | message not found in this session (also returned if `user_id` doesn't own it — doesn't distinguish, by design) |

Resubmitting the same `message_id` overwrites the previous rating/comment — there's
no separate "update" vs "create" call.

---

### GET /tutor/sessions/{session_id}/suggestions
Quick-prompt pills (§4b step 7).

| | |
|---|---|
| Path | `session_id` |
| Query | `user_id` (required) |
| 200 | `{ "suggestions": string[] }` (0–4 items) |
| 403 / 404 | same semantics as the messages endpoints above |

---

### POST /tutor/documents  *(multipart/form-data, not JSON)*
Upload course material (§5b step 2).

| | |
|---|---|
| Form fields | `user_id`, `skill_id`, `file` (PDF/DOCX, max 10 MB) |
| 202 | `{ document_id, skill_id, title, status: "indexing" }` |
| 403 | skill not assigned to this user |
| 413 | file exceeds 10 MB |
| 415 | not a PDF/DOCX |

---

### GET /tutor/documents
List documents for a roadmap (§5b step 1).

| | |
|---|---|
| Query | `user_id` (required), `skill_id` (required) |
| 200 | `{ documents: DocumentSummary[] }` |
| 403 | skill not assigned to this user |

`DocumentSummary`:
```json
{
  "document_id": "88",
  "title": "transformer_guide.pdf",
  "status": "ready",
  "page_count": 42,
  "created_at": "2026-07-08T09:00:00Z"
}
```

---

### GET /tutor/documents/{document_id}/status
Poll ingestion progress (§5b step 3).

| | |
|---|---|
| Path | `document_id` |
| 200 | `{ document_id, status, chunk_count }` |
| 404 | document not found |

`status`: `pending` → `indexing` → `ready` | `failed` (terminal states).

---

### POST /tutor/roadmaps/{skill_id}/complete
Mark a roadmap complete (§6).

| | |
|---|---|
| Path | `skill_id` |
| Body | `{ user_id }` |
| 200 | `{ status: "completed", eligibility_pushed: bool }` |
| 403 | skill not assigned to this user |
| 404 | no roadmap synced yet for this skill (start a session first) |

---

## 8. Suggested client-side state shape

Not prescriptive, but a reasonable shape to generate against:

```
AITutorModuleState {
  userId: string                      // from shell app context, not owned here
  roadmaps: RoadmapItem[]             // GET /tutor/roadmaps, loaded on mount
  selectedSkillId: string | null
  sessions: SessionSummary[]          // GET /tutor/sessions, reloaded on skill change
  selectedSessionId: string | null
  messages: MessageItem[]             // GET/POST .../messages, reloaded on session change
  suggestions: string[]
  documents: DocumentSummary[]        // loaded when the document panel opens
  isSending: boolean                  // composer loading state
  isDocPanelOpen: boolean
}
```

Reload triggers, summarized:
- Roadmap dropdown changes → refetch sessions (drop selected session)
- Session selected → refetch messages + suggestions
- Message sent → append optimistically, then reconcile with the real response;
  no need to refetch the whole message list
- Document uploaded → poll that document's status; no need to refetch the whole
  document list on every tick, just patch that one row
