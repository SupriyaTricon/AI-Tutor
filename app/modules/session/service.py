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
from app.modules.llm.prompt_builder import (
    GENERAL_KNOWLEDGE_DISCLAIMER,
    PROMPT_VERSION,
    RoadmapContext,
    build_messages,
)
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
    blocked_reason: str | None
    skill_name: str
    target_role: str | None
    roadmap_summary: str | None
    allowed_topics: list[str]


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
    result = await guardrail.check(
        state["query"], state["skill_id"], state["user_id"], state["session_id"]
    )
    if not result.passed:
        return {
            **state,
            "guardrail_passed": False,
            "response": BLOCKED_RESPONSE,
            "grounded": False,
            "chunks": [],
            "blocked_reason": result.reason or "Query outside skill scope",
        }
    return {**state, "guardrail_passed": True, "blocked_reason": None}


async def _retrieve_node(state: TutorState, config: RunnableConfig) -> TutorState:
    db = _get_db(config)
    retrieval = RetrievalService(db)
    chunks = await retrieval.retrieve(state["query"], str(state["skill_id"]))
    return {**state, "chunks": chunks}


async def _generate_node(state: TutorState, config: RunnableConfig) -> TutorState:
    roadmap = RoadmapContext(
        skill_name=state["skill_name"],
        target_role=state["target_role"],
        summary=state["roadmap_summary"],
        topics=state["allowed_topics"],
    )
    messages = build_messages(
        state["query"], state["history"], state["chunks"], state["skill_level"], roadmap
    )
    llm = get_llm()
    llm_response = await llm.generate(
        messages, prompt_version=PROMPT_VERSION, max_tokens=settings.llm_max_tokens
    )

    output_guard = OutputGuardrail()
    guard_result = output_guard.check(llm_response.content, state["skill_id"])

    if not guard_result.passed:
        response_text = BLOCKED_RESPONSE
    elif not state["chunks"]:
        # No material was retrieved — the LLM answered from general knowledge.
        # Append the disclaimer deterministically rather than trusting the
        # model to always follow the system prompt's instruction to do so.
        # The model can see its own prior disclaimer in conversation history
        # and imitate/echo it verbatim in a later turn — guard against
        # appending a second copy on top when that happens.
        if llm_response.content.rstrip().endswith(GENERAL_KNOWLEDGE_DISCLAIMER.strip()):
            response_text = llm_response.content
        else:
            response_text = llm_response.content + GENERAL_KNOWLEDGE_DISCLAIMER
    else:
        response_text = llm_response.content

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
