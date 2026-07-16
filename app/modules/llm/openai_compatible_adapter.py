"""
Generic adapter for any OpenAI-wire-compatible chat-completions endpoint.

Covers most common hosted providers (Z.ai/GLM, Cohere's compatibility layer,
OpenAI itself, Groq, Together, Fireworks, DeepSeek, Mistral, OpenRouter) and
local OpenAI-compatible servers (Ollama, vLLM, LM Studio) — all speak the same
`/chat/completions` wire format and only differ by LLM_BASE_URL / LLM_MODEL /
LLM_API_KEY, which are already fully configurable. See factory.py for the
provider-name aliases mapped to this adapter.

Providers with a genuinely different wire protocol (e.g. Anthropic's native
Messages API, Google's Gemini API) are NOT covered here and would need their
own adapter implementing LLMAdapter.
"""
import json
import logging

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from app.core.config import settings
from app.modules.llm.schemas import ChatMessage, LLMResponse

logger = logging.getLogger(__name__)


class OpenAICompatibleAdapter:
    """Any provider exposing an OpenAI-compatible /chat/completions endpoint."""

    def __init__(self) -> None:
        self._client = httpx.AsyncClient(
            base_url=settings.llm_base_url,
            headers={"Authorization": f"Bearer {settings.llm_api_key}"},
            timeout=60.0,
        )

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=8), reraise=True)
    async def generate(
        self,
        messages: list[ChatMessage],
        prompt_version: str,
        max_tokens: int = 1024,
        temperature: float = 0.2,
    ) -> LLMResponse:
        payload = {
            "model": settings.llm_model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        try:
            resp = await self._client.post("/chat/completions", json=payload)
            resp.raise_for_status()
        except httpx.HTTPStatusError as e:
            raise RuntimeError(f"LLM provider error ({e.response.status_code})") from e
        except httpx.TimeoutException:
            raise RuntimeError("LLM request timed out")

        data = resp.json()
        choice = data["choices"][0]
        message = choice["message"]
        finish_reason = choice.get("finish_reason")
        usage = data.get("usage", {})

        # Reasoning-capable models (e.g. Cohere Command A) return the visible
        # answer in `content` and their internal chain-of-thought in a
        # separate `reasoning_content` field. Never surface or persist the
        # latter — it's meant to stay internal to the model, and doing so
        # would leak raw "thinking" text into what the employee sees.
        content = (message.get("content") or "").strip()
        reasoning_content = message.get("reasoning_content") or ""

        if finish_reason == "length":
            logger.warning(
                "LLM response truncated at max_tokens=%d (reasoning_tokens=%s) — "
                "consider raising LLM_MAX_TOKENS if this recurs.",
                max_tokens,
                usage.get("completion_tokens_details", {}).get("reasoning_tokens"),
            )

        # Some providers (observed with Cohere's Command A compat layer) mirror
        # the raw chain-of-thought into `content` when reasoning consumes the
        # entire token budget before any visible answer is produced — content
        # and reasoning_content end up byte-for-byte identical in that case.
        reasoning_leaked = bool(reasoning_content) and content == reasoning_content.strip()

        if not content or reasoning_leaked:
            logger.warning(
                "LLM produced no usable answer (finish_reason=%s, reasoning_len=%d, "
                "reasoning_leaked=%s) — using fallback response.",
                finish_reason,
                len(reasoning_content),
                reasoning_leaked,
            )
            content = (
                "I wasn't able to finish putting that answer together — could you "
                "try rephrasing your question or asking something more specific?"
            )

        return LLMResponse(
            content=content,
            model=data.get("model", settings.llm_model),
            prompt_tokens=usage.get("prompt_tokens", 0),
            completion_tokens=usage.get("completion_tokens", 0),
            prompt_version=prompt_version,
        )

    async def stream(
        self,
        messages: list[ChatMessage],
        prompt_version: str,
    ):
        payload = {
            "model": settings.llm_model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": True,
        }
        async with self._client.stream(
            "POST", "/chat/completions", json=payload
        ) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if line.startswith("data: ") and line != "data: [DONE]":
                    chunk = json.loads(line[6:])
                    delta = chunk["choices"][0]["delta"].get("content", "")
                    if delta:
                        yield delta
