"""Minimal LangGraph investigation skeleton with deterministic-first routing."""

from __future__ import annotations

from typing import Any, Literal, Protocol
from uuid import UUID

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command, interrupt
from pydantic import BaseModel, ConfigDict, Field


class InvestigationSkeletonState(BaseModel):
    """Typed Pydantic v2 state for the Phase 0 LangGraph skeleton."""

    model_config = ConfigDict(extra="forbid")

    tenant_id: UUID
    correlation_id: str
    event_summary: str
    requires_llm: bool = False
    requires_human_approval: bool = False
    status: Literal[
        "received",
        "deterministic_complete",
        "llm_enriched",
        "awaiting_approval",
        "approved",
        "rejected",
    ] = "received"
    llm_calls: int = Field(default=0, ge=0)
    findings: list[str] = Field(default_factory=list)


class CheckpointerFactory(Protocol):
    """Port for creating LangGraph checkpointers (in-memory tests, DB later)."""

    def create(self) -> BaseCheckpointSaver[Any]:
        """Return a configured checkpointer instance."""
        ...


class InMemoryCheckpointerFactory:
    """Lightweight checkpointer factory for unit tests and local runs."""

    def create(self) -> BaseCheckpointSaver[Any]:
        """Return a LangGraph InMemorySaver."""
        return InMemorySaver()


def _deterministic_precheck(state: InvestigationSkeletonState) -> dict[str, Any]:
    """Perform deterministic screening before invoking any LLM."""
    findings = list(state.findings)
    if state.requires_llm:
        findings.append("deterministic_precheck:escalated_to_llm")
        return {"findings": findings}
    findings.append("deterministic_precheck:sufficient_without_llm")
    return {"status": "deterministic_complete", "findings": findings}


def _route_after_precheck(
    state: InvestigationSkeletonState,
) -> Literal["llm_enrich", "approval_gate", "__end__"]:
    if state.requires_llm:
        return "llm_enrich"
    if state.requires_human_approval:
        return "approval_gate"
    return "__end__"


def _llm_enrich_placeholder(state: InvestigationSkeletonState) -> dict[str, Any]:
    """Placeholder node marking where bounded LLM enrichment plugs in (Phase 4)."""
    findings = [*state.findings, "llm_enrichment:skeleton_placeholder"]
    return {"status": "llm_enriched", "llm_calls": state.llm_calls, "findings": findings}


def _route_after_llm(
    state: InvestigationSkeletonState,
) -> Literal["approval_gate", "__end__"]:
    return "approval_gate" if state.requires_human_approval else "__end__"


def _approval_gate(
    state: InvestigationSkeletonState,
) -> Command[Literal["__end__"]]:
    """Pause execution for explicit human approval via LangGraph interrupt."""
    decision = interrupt(
        {
            "question": "Approve investigation recommendation?",
            "event_summary": state.event_summary,
            "tenant_id": str(state.tenant_id),
        }
    )
    approved = bool(decision)
    next_status: Literal["approved", "rejected"] = "approved" if approved else "rejected"
    findings = [*state.findings, f"approval_gate:{next_status}"]
    return Command(
        goto="__end__",
        update={"status": next_status, "findings": findings},
    )


def build_investigation_skeleton_graph(
    *,
    checkpointer_factory: CheckpointerFactory | None = None,
) -> CompiledStateGraph[Any, Any, Any, Any]:
    """Compile the Phase 0 LangGraph skeleton with deterministic-first routing."""
    builder: StateGraph[Any] = StateGraph(InvestigationSkeletonState)
    builder.add_node("deterministic_precheck", _deterministic_precheck)
    builder.add_node("llm_enrich", _llm_enrich_placeholder)
    builder.add_node("approval_gate", _approval_gate)

    builder.add_edge(START, "deterministic_precheck")
    builder.add_conditional_edges("deterministic_precheck", _route_after_precheck)
    builder.add_conditional_edges("llm_enrich", _route_after_llm)

    factory = checkpointer_factory or InMemoryCheckpointerFactory()
    return builder.compile(checkpointer=factory.create())
