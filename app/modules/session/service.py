"""
Session service — LangGraph orchestration graph.

Sequences: guard → retrieve → generate → log
Short-circuits to END (with redirect response) if the input guardrail blocks.
"""
import logging
from typing import Any, TypedDict
from uuid import UUID

import asyncpg
from langgraph.graph import END, StateGraph

from app.models.shared import SkillLevel
from app.modules.guardrail.input_guard import InputGuardrail
from app.modules.guardrail.output_guard import OutputGuardrail
from app.modules.llm.factory import get_llm
from app.modules.llm.prompt_builder import build_messages
from app.modules.retrieval.service import RetrievalService
from app.modules.session.memory import SessionMemory

logger = logging.getLogger(__name__)

BLOCKED_RESPONSE = (
    "I can only help with questions related to your current learning module. "
    "Please ask something related to the course material."
)


class TutorState(TypedDict):
    session_id: int
    user_id: UUID
    skill_id: UUID
    query: str
    skill_level: SkillLevel
    history: list[dict[str, str]]
    guardrail_passed: bool
    chunks: list[Any]
    response: str
    grounded: bool


async def _guard_node(state: TutorState) -> TutorState:
    # TODO: inject db connection — needs to be passed via state or config
    raise NotImplementedError


async def _retrieve_node(state: TutorState) -> TutorState:
    # TODO: inject db connection
    raise NotImplementedError


async def _generate_node(state: TutorState) -> TutorState:
    raise NotImplementedError


def _route_after_guard(state: TutorState) -> str:
    return "retrieve" if state["guardrail_passed"] else END


def build_graph() -> Any:
    """Build and compile the LangGraph tutor graph."""
    graph: StateGraph = StateGraph(TutorState)
    graph.add_node("guard", _guard_node)
    graph.add_node("retrieve", _retrieve_node)
    graph.add_node("generate", _generate_node)
    graph.set_entry_point("guard")
    graph.add_conditional_edges("guard", _route_after_guard)
    graph.add_edge("retrieve", "generate")
    graph.add_edge("generate", END)
    return graph.compile()


# Compiled graph — initialised once
tutor_graph = build_graph()
