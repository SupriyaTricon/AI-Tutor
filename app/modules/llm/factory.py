"""
LLM adapter factory — returns the correct adapter based on config.

Most hosted LLM providers (and local model servers) expose an OpenAI-wire-
compatible /chat/completions endpoint, so a single OpenAICompatibleAdapter
covers all of them — LLM_PROVIDER just needs to be one of the recognized
aliases below, with LLM_BASE_URL / LLM_MODEL / LLM_API_KEY pointed at that
provider.

To add a provider with a genuinely different wire protocol (e.g. Anthropic's
native Messages API, Google's Gemini API):
    1. Create a new adapter file implementing LLMAdapter
    2. Add it to _PROVIDERS below
    3. Set LLM_PROVIDER=<key> in .env
    No other files need to change.
"""
import logging

from app.core.config import settings
from app.modules.llm.base import LLMAdapter
from app.modules.llm.openai_compatible_adapter import OpenAICompatibleAdapter

logger = logging.getLogger(__name__)

# All OpenAI-wire-compatible providers share the same adapter — only
# LLM_BASE_URL / LLM_MODEL / LLM_API_KEY differ between them.
_OPENAI_COMPATIBLE_PROVIDERS = (
    "glm",
    "cohere",
    "openai",
    "groq",
    "together",
    "fireworks",
    "deepseek",
    "mistral",
    "openrouter",
    "perplexity",
    "ollama",
    "vllm",
)

_PROVIDERS: dict[str, type[LLMAdapter]] = {
    name: OpenAICompatibleAdapter  # type: ignore[type-abstract]
    for name in _OPENAI_COMPATIBLE_PROVIDERS
}


def llm_configured() -> bool:
    """Return True if the configured provider has the credentials it needs."""
    return bool(settings.llm_api_key)


def get_llm() -> LLMAdapter:
    """Return an LLM adapter instance for the configured provider."""
    provider = settings.llm_provider
    cls = _PROVIDERS.get(provider)
    if cls is None:
        raise ValueError(
            f"Unknown LLM provider: '{provider}'. "
            f"Available: {list(_PROVIDERS.keys())}"
        )
    logger.info("Using LLM provider: %s (model: %s)", provider, settings.llm_model)
    return cls()
