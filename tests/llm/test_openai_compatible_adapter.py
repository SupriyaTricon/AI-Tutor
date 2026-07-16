"""Tests for the generic OpenAI-compatible LLM adapter (M4)."""
import json
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from tenacity import stop_after_attempt

from app.modules.llm.openai_compatible_adapter import OpenAICompatibleAdapter
from app.modules.llm.schemas import ChatMessage, LLMResponse


def _make_completion_response(
    content: str = "Hello!",
    model: str = "glm-5.2",
    prompt_tokens: int = 10,
    completion_tokens: int = 5,
    reasoning_content: str | None = None,
    finish_reason: str = "stop",
) -> dict:
    message = {"role": "assistant", "content": content}
    if reasoning_content is not None:
        message["reasoning_content"] = reasoning_content
    return {
        "choices": [{"message": message, "finish_reason": finish_reason}],
        "model": model,
        "usage": {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
        },
    }


@pytest.fixture
def adapter() -> OpenAICompatibleAdapter:
    return OpenAICompatibleAdapter()


@pytest.fixture
def messages() -> list[ChatMessage]:
    return [
        ChatMessage(role="system", content="You are a tutor."),
        ChatMessage(role="user", content="What is Python?"),
    ]


class TestGenerate:
    @pytest.mark.asyncio
    async def test_generate_returns_llm_response(
        self, adapter: OpenAICompatibleAdapter, messages: list[ChatMessage]
    ) -> None:
        mock_response = httpx.Response(
            200,
            json=_make_completion_response(),
            request=httpx.Request("POST", "http://test/chat/completions"),
        )
        with patch.object(adapter._client, "post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response
            result = await adapter.generate(messages, prompt_version="v1.0")

        assert isinstance(result, LLMResponse)
        assert result.content == "Hello!"
        assert result.model == "glm-5.2"
        assert result.prompt_tokens == 10
        assert result.completion_tokens == 5
        assert result.prompt_version == "v1.0"

    @pytest.mark.asyncio
    async def test_generate_passes_prompt_version_through(
        self, adapter: OpenAICompatibleAdapter, messages: list[ChatMessage]
    ) -> None:
        mock_response = httpx.Response(
            200,
            json=_make_completion_response(),
            request=httpx.Request("POST", "http://test/chat/completions"),
        )
        with patch.object(adapter._client, "post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response
            result = await adapter.generate(messages, prompt_version="v2.3")

        assert result.prompt_version == "v2.3"

    @pytest.mark.asyncio
    async def test_generate_raises_on_http_error(
        self, adapter: OpenAICompatibleAdapter, messages: list[ChatMessage]
    ) -> None:
        mock_response = httpx.Response(
            500,
            request=httpx.Request("POST", "http://test/chat/completions"),
        )
        with patch.object(adapter._client, "post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response
            with pytest.raises(RuntimeError, match="LLM provider error"):
                await adapter.generate.retry_with(
                    stop=stop_after_attempt(1)
                )(adapter, messages, prompt_version="v1.0")

    @pytest.mark.asyncio
    async def test_generate_raises_on_timeout(
        self, adapter: OpenAICompatibleAdapter, messages: list[ChatMessage]
    ) -> None:
        with patch.object(adapter._client, "post", new_callable=AsyncMock) as mock_post:
            mock_post.side_effect = httpx.TimeoutException("timed out")
            with pytest.raises(RuntimeError, match="LLM request timed out"):
                await adapter.generate.retry_with(
                    stop=stop_after_attempt(1)
                )(adapter, messages, prompt_version="v1.0")

    @pytest.mark.asyncio
    async def test_generate_sends_correct_payload(
        self, adapter: OpenAICompatibleAdapter, messages: list[ChatMessage]
    ) -> None:
        mock_response = httpx.Response(
            200,
            json=_make_completion_response(),
            request=httpx.Request("POST", "http://test/chat/completions"),
        )
        with patch.object(adapter._client, "post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response
            await adapter.generate(messages, prompt_version="v1.0")

        call_args = mock_post.call_args
        assert call_args[0][0] == "/chat/completions"
        payload = call_args[1]["json"]
        assert payload["messages"] == [
            {"role": "system", "content": "You are a tutor."},
            {"role": "user", "content": "What is Python?"},
        ]
        assert "max_tokens" in payload
        assert "temperature" in payload


class TestReasoningContentHandling:
    """Regression tests for the leaked chain-of-thought bug: a reasoning-capable
    provider can exhaust its token budget while still "thinking" and mirror the
    raw reasoning trace into `content` instead of a real answer."""

    @pytest.mark.asyncio
    async def test_uses_content_ignoring_separate_reasoning_field(
        self, adapter: OpenAICompatibleAdapter, messages: list[ChatMessage]
    ) -> None:
        mock_response = httpx.Response(
            200,
            json=_make_completion_response(
                content="The real answer.", reasoning_content="We need to think about this..."
            ),
            request=httpx.Request("POST", "http://test/chat/completions"),
        )
        with patch.object(adapter._client, "post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response
            result = await adapter.generate(messages, prompt_version="v1.0")

        assert result.content == "The real answer."

    @pytest.mark.asyncio
    async def test_falls_back_when_content_is_empty(
        self, adapter: OpenAICompatibleAdapter, messages: list[ChatMessage]
    ) -> None:
        mock_response = httpx.Response(
            200,
            json=_make_completion_response(
                content="", reasoning_content="Still thinking...", finish_reason="length"
            ),
            request=httpx.Request("POST", "http://test/chat/completions"),
        )
        with patch.object(adapter._client, "post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response
            result = await adapter.generate(messages, prompt_version="v1.0")

        assert "Still thinking" not in result.content
        assert "try rephrasing" in result.content.lower()

    @pytest.mark.asyncio
    async def test_falls_back_when_content_mirrors_reasoning(
        self, adapter: OpenAICompatibleAdapter, messages: list[ChatMessage]
    ) -> None:
        leaked = 'We need to respond to the user request: "Help me..." We should not mention...'
        mock_response = httpx.Response(
            200,
            json=_make_completion_response(
                content=leaked, reasoning_content=leaked, finish_reason="length"
            ),
            request=httpx.Request("POST", "http://test/chat/completions"),
        )
        with patch.object(adapter._client, "post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response
            result = await adapter.generate(messages, prompt_version="v1.0")

        assert "We need to respond" not in result.content
        assert "try rephrasing" in result.content.lower()
