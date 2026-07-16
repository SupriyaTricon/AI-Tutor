# M4 — LLM Adapter

**Owner:** Engineer 4

Provides a pluggable interface for LLM generation. GLM-5.2 is the default provider. Most hosted providers and local model servers speak the same OpenAI-compatible wire format, so one adapter covers all of them — see `_OPENAI_COMPATIBLE_PROVIDERS` in `factory.py` for the recognized `LLM_PROVIDER` aliases (glm, cohere, openai, groq, together, fireworks, deepseek, mistral, openrouter, perplexity, ollama, vllm). Adding a provider with a genuinely different wire protocol (e.g. Anthropic, Gemini) requires creating one new file and one line in `factory.py` — nothing else changes.

## Responsibility

- `base.py` — defines the `LLMAdapter` protocol all providers must implement.
- `openai_compatible_adapter.py` — generic implementation for any OpenAI-wire-compatible endpoint (covers GLM/Z.ai, Cohere, OpenAI, Groq, and most others).
- `factory.py` — reads `LLM_PROVIDER` from config and returns the right adapter.
- `prompt_builder.py` — assembles the system prompt, retrieved chunks, and conversation history into a `list[ChatMessage]`.

## Interface consumed by M5

```python
from app.modules.llm.factory import get_llm
from app.modules.llm.prompt_builder import build_messages
from app.modules.llm.schemas import ChatMessage, LLMResponse
```

## Adding a new LLM provider

1. Create `app/modules/llm/<provider>_adapter.py` implementing `LLMAdapter`.
2. Add it to `_PROVIDERS` in `factory.py`.
3. Set `LLM_PROVIDER=<key>` in `.env`.

## Key design constraints

- `LLMResponse` must include `model` and `prompt_version` — these are written to `messages.model_version` and `messages.prompt_version` for regression debugging.
- The system prompt in `prompt_builder.py` contains the scope constraint instruction. Do not weaken or remove it.
- Retries on transient errors (5xx, timeout) should be handled inside the adapter using `tenacity` — do not let transient failures bubble up as user-visible errors.

## Env vars

| Variable | Description |
|----------|-------------|
| `LLM_PROVIDER` | Provider key — `glm` (default) |
| `LLM_BASE_URL` | Z.ai API base URL |
| `LLM_API_KEY` | Z.ai API key |
| `LLM_MODEL` | Model name — `glm-5.2` |
| `LLM_MAX_TOKENS` | Max tokens for responses (default `1024`) |

## Testing

```bash
make test-m4
```

Key things to test: factory returns correct adapter for each provider, unknown provider raises `ValueError`, `prompt_builder` injects skill-level instructions correctly, system prompt scope constraints are present.
