"""Tests for the GLM adapter (M4)."""
import json
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from tenacity import stop_after_attempt

from app.modules.llm.glm_adapter import GLMAdapter
from app.modules.llm.schemas import ChatMessage, LLMResponse


def _make_completion_response(
    content: str = "Hello!",
    model: str = "glm-5.2",
    prompt_tokens: int = 10,
    completion_tokens: int = 5,
) -> dict:
    return {
        "choices": [{"message": {"role": "assistant", "content": content}}],
        "model": model,
        "usage": {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
        },
    }


@pytest.fixture
def adapter() -> GLMAdapter:
    return GLMAdapter()


@pytest.fixture
def messages() -> list[ChatMessage]:
    return [
        ChatMessage(role="system", content="You are a tutor."),
        ChatMessage(role="user", content="What is Python?"),
    ]


class TestGenerate:
    @pytest.mark.asyncio
    async def test_generate_returns_llm_response(
        self, adapter: GLMAdapter, messages: list[ChatMessage]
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
        self, adapter: GLMAdapter, messages: list[ChatMessage]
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
        self, adapter: GLMAdapter, messages: list[ChatMessage]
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
        self, adapter: GLMAdapter, messages: list[ChatMessage]
    ) -> None:
        with patch.object(adapter._client, "post", new_callable=AsyncMock) as mock_post:
            mock_post.side_effect = httpx.TimeoutException("timed out")
            with pytest.raises(RuntimeError, match="LLM request timed out"):
                await adapter.generate.retry_with(
                    stop=stop_after_attempt(1)
                )(adapter, messages, prompt_version="v1.0")

    @pytest.mark.asyncio
    async def test_generate_sends_correct_payload(
        self, adapter: GLMAdapter, messages: list[ChatMessage]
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
