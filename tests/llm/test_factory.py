"""Tests for the LLM adapter factory and prompt builder (M4)."""
import pytest

from app.modules.llm.factory import get_llm
from app.modules.llm.glm_adapter import GLMAdapter


class TestFactory:
    def test_glm_provider_returns_glm_adapter(self) -> None:
        adapter = get_llm()
        assert isinstance(adapter, GLMAdapter)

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
