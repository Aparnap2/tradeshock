"""Deterministic mock-LLM provider and bounded Phase 4 LangGraph investigation flow."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from pydantic import BaseModel, ConfigDict, Field

from tradeshock_agent_runtime.providers import LLMCompletionResult, TModel


class DeterministicMockLLMProvider:
    """Offline mock LLM provider producing strictly typed structured outputs.

    Used when no paid LLM is configured (zero network cost, 100% deterministic).
    """

    def __init__(self, *, model_name: str = "mock-deterministic-v1") -> None:
        self._model_name = model_name

    async def complete_structured(
        self,
        *,
        system_prompt: str,  # noqa: ARG002
        user_prompt: str,
        response_model: type[TModel],
        correlation_id: str,  # noqa: ARG002
        tenant_id: UUID | None = None,  # noqa: ARG002
        token_budget: int | None = None,  # noqa: ARG002
    ) -> LLMCompletionResult[TModel]:
        snippet = user_prompt.strip().splitlines()[0][:160] if user_prompt.strip() else "No input"
        candidate: dict[str, Any] = {
            "summary": f"[MOCK_LLM] Structured synthesis based on verified evidence: {snippet}",
            "severity": "high",
            "claim_type": "inference",
        }
        fields = set(response_model.model_fields.keys())
        filtered = {k: v for k, v in candidate.items() if k in fields}
        validated = response_model.model_validate(filtered)
        return LLMCompletionResult(
            data=validated,
            provider="mock-local",
            model=self._model_name,
            input_tokens=max(1, len(user_prompt) // 4),
            output_tokens=24,
            estimated_cost_usd=Decimal("0"),
            latency_ms=1,
        )


@dataclass(frozen=True, slots=True)
class GroundedClaim:
    claim_type: Literal["fact", "inference", "assumption", "unknown"]
    statement: str
    cited_evidence_ids: tuple[str, ...]
    grounded: bool


def verify_claim_citations(
    *,
    claims: list[GroundedClaim],
    valid_evidence_ids: set[str],
) -> tuple[list[GroundedClaim], list[str]]:
    """Reject any claim citing an evidence ID not in ``valid_evidence_ids``."""
    accepted: list[GroundedClaim] = []
    rejected_reasons: list[str] = []
    for claim in claims:
        if not claim.cited_evidence_ids and claim.claim_type in {"fact", "inference"}:
            rejected_reasons.append(f"missing_citation:{claim.statement[:60]}")
            continue
        fabricated = [cid for cid in claim.cited_evidence_ids if cid not in valid_evidence_ids]
        if fabricated:
            rejected_reasons.append(f"fabricated_citation:{','.join(fabricated)}")
            continue
        accepted.append(claim)
    return accepted, rejected_reasons


class InvestigationGraphState(BaseModel):
    """Typed Pydantic v2 state for the bounded Phase 4 investigation workflow."""

    model_config = ConfigDict(extra="forbid")

    tenant_id: UUID
    investigation_id: UUID
    event_summary: str
    affected_supplier_count: int = 0
    evidence_ids: list[str] = Field(default_factory=list)
    has_conflicts: bool = False
    budget_steps: int = 6
    steps_executed: int = 0
    tokens_used: int = 0
    status: str = "triggered"
    summary: str = ""
    confidence: Decimal = Decimal("0.00")
    trace: list[str] = Field(default_factory=list)


def _precheck(state: InvestigationGraphState) -> dict[str, Any]:
    next_steps = state.steps_executed + 1
    if state.affected_supplier_count == 0:
        return {
            "steps_executed": next_steps,
            "status": "closed_no_exposure",
            "confidence": Decimal("0.90"),
            "summary": "Deterministic pre-check found zero matching suppliers; LLM skipped.",
            "trace": [*state.trace, "precheck:no_exposure_llm_skipped"],
        }
    return {
        "steps_executed": next_steps,
        "status": "investigating",
        "trace": [*state.trace, f"precheck:exposed_suppliers={state.affected_supplier_count}"],
    }


def _route_precheck(state: InvestigationGraphState) -> Literal["synthesize", "__end__"]:
    if state.affected_supplier_count == 0 or state.steps_executed >= state.budget_steps:
        return "__end__"
    return "synthesize"


def _synthesize(state: InvestigationGraphState) -> dict[str, Any]:
    conflict_note = (
        " Conflicting evidence preserved for human review." if state.has_conflicts else ""
    )
    confidence = Decimal("0.62") if state.has_conflicts else Decimal("0.82")
    if not state.evidence_ids:
        confidence = Decimal("0.35")
    summary = (
        f"[MOCK_LLM] Investigation linked '{state.event_summary}' to "
        f"{state.affected_supplier_count} supplier(s) across {len(state.evidence_ids)} "
        f"evidence item(s).{conflict_note}"
    )
    return {
        "steps_executed": state.steps_executed + 1,
        "tokens_used": state.tokens_used + max(12, len(state.event_summary) // 4),
        "status": "decision_ready",
        "confidence": confidence,
        "summary": summary,
        "trace": [*state.trace, "synthesize:mock_llm_grounded"],
    }


def build_investigation_graph(
    *,
    checkpointer: BaseCheckpointSaver[Any] | None = None,
) -> CompiledStateGraph[Any, Any, Any, Any]:
    """Compile the bounded Phase 4 investigation graph with durable or in-memory checkpointer."""
    builder: StateGraph[Any] = StateGraph(InvestigationGraphState)
    builder.add_node("precheck", _precheck)
    builder.add_node("synthesize", _synthesize)
    builder.add_edge(START, "precheck")
    builder.add_conditional_edges("precheck", _route_precheck)
    builder.add_edge("synthesize", "__end__")
    return builder.compile(checkpointer=checkpointer or InMemorySaver())
