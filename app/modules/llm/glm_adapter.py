"""
GLM-5.2 adapter — calls the Z.ai OpenAI-compatible chat-completions endpoint.
"""
import logging

import httpx

from app.core.config import settings
from app.modules.llm.schemas import ChatMessage, LLMResponse

logger = logging.getLogger(__name__)

PROMPT_VERSION = "v0.1"


class GLMAdapter:
    """GLM-5.2 via Z.ai hosted API (OpenAI-compatible endpoint)."""

    def __init__(self) -> None:
        self._client = httpx.AsyncClient(
            base_url=settings.llm_base_url,
            headers={"Authorization": f"Bearer {settings.llm_api_key}"},
            timeout=60.0,
        )

    async def generate(
        self,
        messages: list[ChatMessage],
        max_tokens: int = 1024,
        temperature: float = 0.2,
    ) -> LLMResponse:
        """
        Call the GLM-5.2 chat completions endpoint.

        TODO: POST to /chat/completions with messages, model, max_tokens, temperature
        TODO: parse response content, model, and usage from the JSON
        TODO: add retry logic via tenacity for transient errors
        TODO: raise LLMError on non-2xx responses
        """
        raise NotImplementedError

    async def stream(self, messages: list[ChatMessage]):  # type: ignore[override]
        """
        Stream tokens from GLM-5.2.

        TODO: implement SSE streaming
        """
        raise NotImplementedError
