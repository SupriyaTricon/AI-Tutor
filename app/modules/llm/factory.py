"""
LLM adapter factory — returns the correct adapter based on config.

Cohere is the only supported provider. To add another:
    1. Create a new adapter file implementing LLMAdapter
    2. Add it to _PROVIDERS below
    3. Set LLM_PROVIDER=<key> in .env
"""
import logging

from app.core.config import settings
from app.modules.llm.base import LLMAdapter
from app.modules.llm.cohere_adapter import CohereAdapter

logger = logging.getLogger(__name__)

_PROVIDERS: dict[str, type[LLMAdapter]] = {
    "cohere": CohereAdapter,  # type: ignore[type-abstract]
}


def llm_configured() -> bool:
    """Return True if the configured provider has the credentials it needs."""
    if settings.llm_provider == "cohere":
        return bool(settings.cohere_api_key)
    return False


def get_llm() -> LLMAdapter:
    """Return an LLM adapter instance for the configured provider."""
    provider = settings.llm_provider
    cls = _PROVIDERS.get(provider)
    if cls is None:
        raise ValueError(
            f"Unknown LLM provider: '{provider}'. "
            f"Available: {list(_PROVIDERS.keys())}"
        )
    logger.info("Using LLM provider: %s (model: %s)", provider, settings.cohere_model)
    return cls()
