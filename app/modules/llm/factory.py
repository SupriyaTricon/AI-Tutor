"""
LLM adapter factory — returns the correct adapter based on config.

To add a new provider:
    1. Create a new adapter file (e.g. openai_adapter.py) implementing LLMAdapter
    2. Add it to _PROVIDERS below
    3. Set LLM_PROVIDER=<key> in .env
    No other files need to change.
"""
import logging

from app.core.config import settings
from app.modules.llm.base import LLMAdapter
from app.modules.llm.glm_adapter import GLMAdapter

logger = logging.getLogger(__name__)

_PROVIDERS: dict[str, type[LLMAdapter]] = {
    "glm": GLMAdapter,  # type: ignore[type-abstract]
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
