"""
Session service — LangGraph orchestration graph.

Sequences: guard → retrieve → generate → log
Short-circuits to END (with redirect response) if the input guardrail blocks.
"""
import logging
from typing import Any, TypedDict
from uuid import UUID

import asyncpg
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, StateGraph

from app.core.config import settings
from app.models.shared import SkillLevel
from app.modules.guardrail.input_guard import InputGuardrail
from app.modules.guardrail.output_guard import OutputGuardrail
from app.modules.llm.factory import get_llm
from app.modules.llm.prompt_builder import build_messages
from app.modules.retrieval.schemas import RetrievedChunk
from app.modules.retrieval.service import RetrievalService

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
    chunks: list[RetrievedChunk]
    response: str
    grounded: bool
    model_version: str
    prompt_version: str


def _get_db(config: RunnableConfig) -> asyncpg.Connection:
    """Pull the per-request db connection out of the graph's runtime config."""
    db = config.get("configurable", {}).get("db")
    if db is None:
        raise RuntimeError(
            "tutor_graph invoked without a db connection in config['configurable']['db']"
        )
    return db  # type: ignore[no-any-return]


async def _guard_node(state: TutorState, config: RunnableConfig) -> TutorState:
    db = _get_db(config)
    guardrail = InputGuardrail(db)
    result = await guardrail.check(state["query"], state["skill_id"], state["user_id"], state["session_id"])
    if not result.passed:
        return {
            **state,
            "guardrail_passed": False,
            "response": BLOCKED_RESPONSE,
            "grounded": False,
            "chunks": [],
        }
    return {**state, "guardrail_passed": True}


async def _retrieve_node(state: TutorState, config: RunnableConfig) -> TutorState:
    db = _get_db(config)
    retrieval = RetrievalService(db)
    chunks = await retrieval.retrieve(state["query"], state["skill_id"])
    return {**state, "chunks": chunks}


async def _generate_node(state: TutorState, config: RunnableConfig) -> TutorState:
    messages = build_messages(
        state["query"], state["history"], state["chunks"], state["skill_level"]
    )
    llm = get_llm()
    llm_response = await llm.generate(messages, max_tokens=settings.llm_max_tokens)

    output_guard = OutputGuardrail()
    guard_result = output_guard.check(llm_response.content, state["skill_id"])
    response_text = llm_response.content if guard_result.passed else BLOCKED_RESPONSE

    return {
        **state,
        "response": response_text,
        "grounded": bool(state["chunks"]) and guard_result.passed,
        "model_version": llm_response.model,
        "prompt_version": llm_response.prompt_version,
    }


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
