"""
Abstract LLM adapter protocol.

All LLM providers must implement this interface.
The rest of the codebase depends only on this contract — never on a
specific provider implementation.
"""
from typing import AsyncIterator, Protocol, runtime_checkable

from app.modules.llm.schemas import ChatMessage, LLMResponse


@runtime_checkable
class LLMAdapter(Protocol):
    async def generate(
        self,
        messages: list[ChatMessage],
        max_tokens: int = 1024,
        temperature: float = 0.2,
    ) -> LLMResponse:
        """Generate a complete response from a list of chat messages."""
        ...

    async def stream(
        self,
        messages: list[ChatMessage],
    ) -> AsyncIterator[str]:
        """Stream a response token by token."""
        ...
