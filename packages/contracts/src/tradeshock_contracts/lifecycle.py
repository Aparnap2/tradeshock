"""Pydantic v2 contracts for Phases 2-8 lifecycle APIs."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import Field

from tradeshock_contracts.api import StrictModel


class EventSourceCreateRequest(StrictModel):
    name: str = Field(min_length=1, max_length=120)
    source_type: Literal["http_json", "rss", "gdelt", "manual", "synthetic"] = "manual"
    endpoint_url: str | None = None
    reliability_score: Decimal = Field(default=Decimal("0.70"), ge=Decimal("0"), le=Decimal("1"))
    license_note: str = Field(default="synthetic", max_length=200)
    connector_config: dict[str, Any] = Field(default_factory=dict)
    is_synthetic: bool = False
    poll_interval_seconds: int | None = Field(default=None, ge=10, le=86400)


class EventSourceResponse(StrictModel):
    id: UUID
    name: str
    source_type: str
    endpoint_url: str | None
    reliability_score: Decimal
    license_note: str
    status: str
    is_synthetic: bool
    last_polled_at: datetime | None
    connector_config: dict[str, Any] = Field(default_factory=dict)
    last_error: str | None = None
    consecutive_failures: int = 0
    poll_interval_seconds: int | None = None
    next_poll_at: datetime | None = None
    poll_lease_owner: str | None = None
    poll_lease_expires_at: datetime | None = None


class EventIngestRequest(StrictModel):
    source_id: UUID | None = None
    title: str = Field(min_length=1, max_length=300)
    body: str = Field(min_length=1, max_length=20000)
    category: (
        Literal["geopolitical", "weather", "logistics", "regulatory", "financial", "operational"]
        | None
    ) = None
    severity: Literal["low", "medium", "high", "critical"] = "medium"
    source_url: str | None = None
    published_at: datetime | None = None
    is_synthetic: bool = False


class EventReviewRequest(StrictModel):
    review_status: Literal["unreviewed", "confirmed", "dismissed", "needs_follow_up"]
    severity: Literal["low", "medium", "high", "critical"] | None = None


class EventResponse(StrictModel):
    id: UUID
    title: str
    category: str
    severity: str
    fingerprint: str
    countries: list[str]
    port_codes: list[str]
    keywords: list[str]
    prompt_injection_suspected: bool
    duplicate_count: int
    review_status: str
    published_at: datetime | None
    retrieved_at: datetime
    is_synthetic: bool
    deduplicated: bool = False
    normalized_title: str = ""
    language: str = "en"
    source_reliability: Decimal | None = None
    source_id: UUID | None = None
    source_url: str | None = None
    corroboration_status: str = "single_source"
    independent_source_count: int = 1
    corroboration_score: Decimal | None = None


class EventCorroborationResponse(StrictModel):
    id: UUID
    source_id: UUID | None
    source_key: str
    source_domain: str | None
    source_url: str | None
    observed_title: str
    observed_at: datetime
    reliability_score: Decimal
    similarity_score: Decimal
    match_kind: str


class ExposureMatchResponse(StrictModel):
    supplier_id: str
    supplier_name: str
    exposure_type: Literal["direct", "indirect"]
    confidence: Decimal
    reasons: list[str]
    criticality: str
    substitutability: str


class ExposureGapResponse(StrictModel):
    entity_type: str
    entity_id: str
    missing_reason: str


class ExposureResponse(StrictModel):
    event_id: UUID
    overall_confidence: Decimal
    affected_suppliers: list[ExposureMatchResponse]
    affected_po_count: int
    affected_po_value: Decimal | None
    affected_sku_codes: list[str]
    gaps: list[ExposureGapResponse]


class InvestigationCreateRequest(StrictModel):
    event_id: UUID
    disruption_days: int = Field(default=30, ge=1, le=365)
    budget_tokens: int = Field(default=2000, ge=100, le=50000)
    include_conflict_demo: bool = False


class InvestigationReassessRequest(StrictModel):
    reason: str = Field(default="manual_reassessment", max_length=300)
    disruption_days: int | None = Field(default=None, ge=1, le=365)


class EvidenceResponse(StrictModel):
    id: UUID
    source_type: str
    source_ref: str
    excerpt: str
    claim_type: str
    reliability_score: Decimal
    conflicts_with_id: UUID | None


class InvestigationResponse(StrictModel):
    id: UUID
    event_id: UUID
    status: str
    thread_id: str
    confidence: Decimal
    has_conflicts: bool
    budget_tokens: int
    tokens_used: int
    steps_executed: int
    summary: str
    exposure_snapshot: dict[str, Any]
    trace_log: list[dict[str, Any]]
    evidence: list[EvidenceResponse] = Field(default_factory=list)
    created_at: datetime
    stage: str = "received"
    engine_mode: str = "MOCK_LLM"
    heartbeat_at: datetime | None = None
    failure_reason: str | None = None
    stages_completed: list[str] = Field(default_factory=list)
    resumed_from_checkpoint: bool = False
    lifecycle_phase: str = "detected"
    lifecycle_reason: str | None = None


class ScenarioCreateRequest(StrictModel):
    investigation_id: UUID | None = None
    name: str = Field(min_length=1, max_length=120)
    best_days: int = Field(default=10, ge=1, le=365)
    base_days: int = Field(default=30, ge=1, le=365)
    worst_days: int = Field(default=60, ge=1, le=365)
    expedite_premium_rate: Decimal = Field(
        default=Decimal("0.20"), ge=Decimal("0"), le=Decimal("2")
    )
    alt_sourcing_premium_rate: Decimal = Field(
        default=Decimal("0.15"), ge=Decimal("0"), le=Decimal("2")
    )


class ScenarioResponse(StrictModel):
    id: UUID
    name: str
    formula_version: str
    inputs_snapshot: dict[str, Any]
    outputs_snapshot: dict[str, Any]
    missing_inputs: list[str]
    created_at: datetime


class SandboxSkuSnapshot(StrictModel):
    sku_code: str = Field(min_length=1, max_length=120)
    available_inventory: Decimal | None = Field(default=None, ge=0)
    avg_daily_demand: Decimal | None = Field(default=None, ge=0)
    open_po_qty: Decimal | None = Field(default=None, ge=0)
    unit_cost: Decimal | None = Field(default=None, ge=0)
    selling_price: Decimal | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, max_length=8)


class SandboxScenarioCreateRequest(StrictModel):
    name: str = Field(default="Procurement sandbox scenario", min_length=1, max_length=120)
    investigation_id: UUID | None = None
    delay_days: int = Field(default=14, ge=1, le=365)
    demand_multiplier: Decimal = Field(default=Decimal("1.0"), gt=0, le=10)
    alternative_supplier_lead_time_days: int | None = Field(default=None, ge=0, le=365)
    alternative_supplier_qualified: bool = False
    emergency_procurement_premium_rate: Decimal = Field(default=Decimal("0.20"), ge=0, le=2)
    alternative_supplier_premium_rate: Decimal = Field(default=Decimal("0.00"), ge=0, le=1)
    partial_fulfilment_ratio: Decimal = Field(default=Decimal("1.0"), ge=0, le=1)
    injected_failure_mode: (
        Literal[
            "none",
            "alternative_supplier_unavailable",
            "emergency_procurement_unavailable",
        ]
        | None
    ) = None
    seed: int = Field(default=20261225, ge=0)
    sku_inputs: list[SandboxSkuSnapshot] = Field(default_factory=list, max_length=50)


class SandboxResetRequest(StrictModel):
    seed: int = Field(default=20261225, ge=0)
    clear_runs: bool = True


class SandboxResetResponse(StrictModel):
    cleared_runs: int
    seed: int
    formula_version: str
    sku_inputs: list[SandboxSkuSnapshot]


class RecommendationResponse(StrictModel):
    id: UUID
    investigation_id: UUID
    option_key: str
    title: str
    action_type: str
    weighted_score: Decimal
    estimated_cost_usd: Decimal | None
    time_to_effect_days: int
    trade_offs: list[str]
    preconditions: list[str]
    requires_approval: bool
    decision_status: str
    rejection_reason: str | None
    lineage: dict[str, Any]


class RecommendationDecisionRequest(StrictModel):
    decision_status: Literal["accepted", "rejected"]
    rejection_reason: str | None = Field(default=None, max_length=500)


class ActionCreateRequest(StrictModel):
    recommendation_id: UUID | None = None
    action_type: str = Field(min_length=1, max_length=64)
    payload: dict[str, Any]
    idempotency_key: str = Field(min_length=1, max_length=128)
    dry_run: bool = True


class ActionApproveRequest(StrictModel):
    decision: Literal["approved", "rejected"]
    expires_in_seconds: int = Field(default=3600, ge=60, le=604800)


class ActionExecuteRequest(StrictModel):
    payload: dict[str, Any] | None = None
    dry_run: bool = True


class ActionDispatchResponse(StrictModel):
    id: UUID
    action_id: UUID
    idempotency_key: str
    target_url: str
    payload_hash: str
    status: str
    attempts: int
    last_status_code: int | None
    receipt_id: str | None
    response_json: dict[str, Any]
    last_error: str | None
    dispatched_at: datetime | None
    verified_at: datetime | None


class ActionResponse(StrictModel):
    id: UUID
    recommendation_id: UUID | None
    action_type: str
    payload: dict[str, Any]
    payload_hash: str
    idempotency_key: str
    approval_status: str
    approved_payload_hash: str | None
    approval_expires_at: datetime | None
    execution_status: str
    dry_run: bool
    execution_result: dict[str, Any]
    verification_status: str
    verification_evidence: dict[str, Any]
    attempts: int
    last_error: str | None
    created_at: datetime
    dispatch: ActionDispatchResponse | None = None


class MLModelVersionResponse(StrictModel):
    id: UUID
    model_name: str
    version: str
    algorithm: str
    validation_scope: str
    dataset_version: str
    status: str
    metrics: dict[str, Any]
    limitations: list[str]
    promoted_at: datetime | None


class AuditEventResponse(StrictModel):
    id: UUID
    event_type: str
    outcome: str
    correlation_id: str
    actor_user_id: UUID | None
    payload_hash: str | None
    metadata: dict[str, Any]
    created_at: datetime


class UsageRecordResponse(StrictModel):
    id: UUID
    correlation_id: str
    provider: str
    model: str
    operation: str
    input_tokens: int
    output_tokens: int
    estimated_cost_usd: Decimal
    latency_ms: int
    status: str
    created_at: datetime
