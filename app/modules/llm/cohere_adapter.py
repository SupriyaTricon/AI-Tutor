"""
Cohere adapter — calls Cohere Chat via the cohere async SDK.

Implements the LLMAdapter protocol so it is a drop-in replacement for any
other provider registered in the factory.
"""
import logging

from app.core.config import settings
from app.modules.llm.schemas import ChatMessage, LLMResponse

logger = logging.getLogger(__name__)

PROMPT_VERSION = "v0.1"


class CohereAdapter:
    """Cohere Chat (v2 API) via the cohere async SDK."""

    def __init__(self) -> None:
        import cohere  # lazy import — only required when in use

        self._client = cohere.AsyncClientV2(api_key=settings.cohere_api_key)
        self._model = settings.cohere_model

    async def generate(
        self,
        messages: list[ChatMessage],
        max_tokens: int = 1024,
        temperature: float = 0.2,
    ) -> LLMResponse:
        """Call the Cohere v2 chat endpoint and return the assistant text."""
        cohere_messages = [{"role": m.role, "content": m.content} for m in messages]
        try:
            resp = await self._client.chat(
                model=self._model,
                messages=cohere_messages,
                max_tokens=max_tokens,
                temperature=temperature,
            )
            parts = getattr(resp.message, "content", None) or []
            text = "".join(getattr(p, "text", "") for p in parts)
        except Exception as exc:
            from app.core.exceptions import LLMError

            raise LLMError(f"Cohere error: {exc}") from exc

        return LLMResponse(
            content=text.strip(),
            model=self._model,
            prompt_version=PROMPT_VERSION,
        )

    async def stream(self, messages: list[ChatMessage]):  # type: ignore[override]
        raise NotImplementedError("Streaming not yet implemented for CohereAdapter")
