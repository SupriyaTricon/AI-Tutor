"""
GLM-5.2 adapter — calls the Z.ai OpenAI-compatible chat-completions endpoint.
"""
import json
import logging

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from app.core.config import settings
from app.modules.llm.schemas import ChatMessage, LLMResponse

logger = logging.getLogger(__name__)


class GLMAdapter:
    """GLM-5.2 via Z.ai hosted API (OpenAI-compatible endpoint)."""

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
        choice = data["choices"][0]["message"]
        usage = data.get("usage", {})

        return LLMResponse(
            content=choice["content"],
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
