"""Tests for the LLM adapter factory and prompt builder (M4)."""
from unittest.mock import patch

import pytest

from app.models.shared import SkillLevel
from app.modules.llm.base import LLMAdapter
from app.modules.llm.factory import get_llm
from app.modules.llm.openai_compatible_adapter import OpenAICompatibleAdapter
from app.modules.llm.prompt_builder import build_messages
from app.modules.llm.schemas import ChatMessage
from app.modules.retrieval.schemas import RetrievedChunk


class TestFactory:
    def test_glm_provider_returns_openai_compatible_adapter(self) -> None:
        adapter = get_llm()
        assert isinstance(adapter, OpenAICompatibleAdapter)

    @pytest.mark.parametrize(
        "provider",
        ["glm", "cohere", "openai", "groq", "together", "fireworks", "deepseek", "mistral"],
    )
    def test_common_providers_all_resolve_to_openai_compatible_adapter(
        self, provider: str
    ) -> None:
        with patch("app.modules.llm.factory.settings") as mock_settings:
            mock_settings.llm_provider = provider
            mock_settings.llm_model = "some-model"
            adapter = get_llm()
        assert isinstance(adapter, OpenAICompatibleAdapter)

    def test_adapter_satisfies_protocol(self) -> None:
        adapter = get_llm()
        assert isinstance(adapter, LLMAdapter)

    def test_unknown_provider_raises_value_error(self) -> None:
        with patch("app.modules.llm.factory.settings") as mock_settings:
            mock_settings.llm_provider = "unknown_provider"
            with pytest.raises(ValueError, match="Unknown LLM provider"):
                get_llm()


class TestPromptBuilder:
    def test_system_prompt_contains_scope_constraint(self) -> None:
        messages = build_messages(
            query="What is Python?",
            history=[],
            chunks=[],
            skill_level=SkillLevel.INTERMEDIATE,
        )
        system = messages[0].content
        assert "prefer them" in system.lower()
        assert "scope check first" in system.lower()
        assert "decline" in system.lower()

    def test_skill_level_instruction_injected_for_beginner(self) -> None:
        messages = build_messages(
            query="Explain OOP",
            history=[],
            chunks=[],
            skill_level=SkillLevel.BEGINNER,
        )
        system = messages[0].content
        assert "explain concepts simply" in system.lower()
        assert "avoid jargon" in system.lower()

    def test_skill_level_instruction_injected_for_advanced(self) -> None:
        messages = build_messages(
            query="Explain OOP",
            history=[],
            chunks=[],
            skill_level=SkillLevel.ADVANCED,
        )
        system = messages[0].content
        assert "strong domain knowledge" in system.lower()
        assert "nuance and edge cases" in system.lower()

    def test_chunks_formatted_with_section_and_page_attribution(self) -> None:
        chunks = [
            RetrievedChunk(
                chunk_id="c1",
                doc_id="d1",
                section_title="Introduction",
                page_number=3,
                chunk_text="Python is a programming language.",
                similarity=0.9,
            ),
            RetrievedChunk(
                chunk_id="c2",
                doc_id="d1",
                section_title=None,
                page_number=7,
                chunk_text="It supports multiple paradigms.",
                similarity=0.85,
            ),
        ]
        messages = build_messages(
            query="What is Python?",
            history=[],
            chunks=chunks,
            skill_level=SkillLevel.INTERMEDIATE,
        )
        system = messages[0].content
        assert "Introduction" in system
        assert "Page 3" in system
        assert "Page 7" in system
        assert "Python is a programming language." in system
        assert "It supports multiple paradigms." in system

    def test_history_turns_appended_in_order(self) -> None:
        history = [
            {"role": "user", "content": "First question"},
            {"role": "assistant", "content": "First answer"},
            {"role": "user", "content": "Second question"},
            {"role": "assistant", "content": "Second answer"},
        ]
        messages = build_messages(
            query="Third question",
            history=history,
            chunks=[],
            skill_level=SkillLevel.INTERMEDIATE,
        )
        # system + 4 history turns + 1 user query = 6 messages
        assert len(messages) == 6
        assert messages[0].role == "system"
        assert messages[1].content == "First question"
        assert messages[2].content == "First answer"
        assert messages[3].content == "Second question"
        assert messages[4].content == "Second answer"
        assert messages[5].role == "user"
        assert messages[5].content == "Third question"
