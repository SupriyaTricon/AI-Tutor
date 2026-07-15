"""Tests for the LLM adapter factory and prompt builder (M4)."""
from unittest.mock import patch

import pytest

from app.modules.llm.cohere_adapter import CohereAdapter
from app.modules.llm.factory import get_llm


class TestFactory:
    def test_cohere_provider_returns_cohere_adapter(self) -> None:
        # Pin the provider so the test does not depend on the ambient .env value.
        with patch("app.modules.llm.factory.settings.llm_provider", "cohere"), \
             patch("app.modules.llm.factory.settings.cohere_api_key", "test-key"):
            adapter = get_llm()
        assert isinstance(adapter, CohereAdapter)

    def test_unknown_provider_raises_value_error(self) -> None:
        pytest.skip("Not yet implemented — requires settings override in test")


class TestPromptBuilder:
    def test_system_prompt_contains_scope_constraint(self) -> None:
        pytest.skip("Not yet implemented")

    def test_skill_level_instruction_injected_for_beginner(self) -> None:
        pytest.skip("Not yet implemented")

    def test_skill_level_instruction_injected_for_advanced(self) -> None:
        pytest.skip("Not yet implemented")

    def test_chunks_formatted_with_section_and_page_attribution(self) -> None:
        pytest.skip("Not yet implemented")

    def test_history_turns_appended_in_order(self) -> None:
        pytest.skip("Not yet implemented")
