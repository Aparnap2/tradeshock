"""Pydantic v2 contracts for v0.2 connectors, context, RAG, monitoring, ML, reports."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import Field

from tradeshock_contracts.api import StrictModel
from tradeshock_contracts.lifecycle import (
    EventCorroborationResponse,
    EventResponse,
    EventSourceResponse,
)

SeverityLiteral = Literal["low", "medium", "high", "critical"]
RuleTypeLiteral = Literal[
    "exposure_threshold",
    "critical_supplier_region_event",
    "shipment_delay",
    "inventory_below_safety",
    "new_event_for_investigation",
]


# --- Connectors & event intelligence ---


class SourceSyncRequest(StrictModel):
    limit: int = Field(default=25, ge=1, le=100)


class ConnectorRunResponse(StrictModel):
    id: UUID
    source_id: UUID
    status: str
    fetched_count: int
    accepted_count: int
    duplicate_count: int
    error_count: int
    errors: list[dict[str, Any]]
    correlation_id: str
    started_at: datetime
    finished_at: datetime | None
    trigger_mode: str = "manual"
    corroborated_count: int = 0


class SourceSyncResponse(StrictModel):
    source: EventSourceResponse
    run: ConnectorRunResponse
    events: list[EventResponse]


class RelatedEventResponse(StrictModel):
    event_id: UUID
    title: str
    category: str
    severity: str
    similarity: Decimal
    reasons: list[str]
    retrieved_at: datetime | None


class EventDetailResponse(StrictModel):
    event: EventResponse
    sanitized_body: str
    normalized_title: str
    language: str
    source_reliability: Decimal | None
    external_id: str | None
    extraction_metadata: dict[str, Any]
    source_name: str | None
    related_events: list[RelatedEventResponse]
    corroborations: list[EventCorroborationResponse] = Field(default_factory=list)


# --- Business context ---


class CustomerCreateRequest(StrictModel):
    name: str = Field(min_length=1, max_length=200)
    country_code: str | None = Field(default=None, max_length=2)
    is_synthetic: bool = False


class CustomerResponse(StrictModel):
    id: UUID
    name: str
    normalized_name: str
    country_code: str | None
    is_synthetic: bool
    created_at: datetime


class CustomerCommitmentCreateRequest(StrictModel):
    customer_id: UUID
    sku_id: UUID
    quantity: Decimal | None = Field(default=None, gt=Decimal("0"))
    contracted_price: Decimal | None = Field(default=None, ge=Decimal("0"))
    currency: str | None = Field(default=None, max_length=3)
    due_date: date | None = None
    status: Literal["open", "fulfilled", "cancelled"] = "open"
    is_synthetic: bool = False


class CustomerCommitmentResponse(StrictModel):
    id: UUID
    customer_id: UUID
    customer_name: str
    sku_id: UUID
    sku_code: str
    quantity: Decimal | None
    contracted_price: Decimal | None
    currency: str | None
    due_date: date | None
    status: str
    is_synthetic: bool
    created_at: datetime


class SupplierContractCreateRequest(StrictModel):
    supplier_id: UUID
    contract_ref: str = Field(min_length=1, max_length=80)
    annual_value: Decimal | None = Field(default=None, ge=Decimal("0"))
    currency: str | None = Field(default=None, max_length=3)
    lead_time_days: int | None = Field(default=None, ge=0, le=365)
    incoterm: str | None = Field(default=None, max_length=16)
    status: Literal["active", "expired", "pending"] = "active"
    is_synthetic: bool = False


class SupplierContractResponse(StrictModel):
    id: UUID
    supplier_id: UUID
    supplier_name: str
    contract_ref: str
    annual_value: Decimal | None
    currency: str | None
    lead_time_days: int | None
    incoterm: str | None
    status: str
    is_synthetic: bool
    created_at: datetime


class WarehouseCreateRequest(StrictModel):
    code: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=120)
    country_code: str | None = Field(default=None, max_length=2)
    is_synthetic: bool = False


class WarehouseResponse(StrictModel):
    id: UUID
    code: str
    name: str
    country_code: str | None
    is_synthetic: bool
    created_at: datetime


class ContextSeedResponse(StrictModel):
    scenario_name: str
    is_synthetic: bool
    customers_created: int
    commitments_created: int
    contracts_created: int
    warehouses_created: int
    documents_created: int
    assumptions: list[str]


class DocumentCreateRequest(StrictModel):
    title: str = Field(min_length=1, max_length=240)
    doc_type: str = Field(default="internal", min_length=1, max_length=40)
    source_ref: str = Field(min_length=1, max_length=300)
    content: str = Field(min_length=1, max_length=200_000)
    metadata: dict[str, Any] = Field(default_factory=dict)
    is_synthetic: bool = False


class DocumentResponse(StrictModel):
    id: UUID
    title: str
    doc_type: str
    source_ref: str
    version: int
    chunk_count: int
    embedding_model: str
    metadata: dict[str, Any]
    is_synthetic: bool
    created_at: datetime


class DocumentSearchRequest(StrictModel):
    query: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)


class RetrievedChunkResponse(StrictModel):
    chunk_id: UUID
    document_id: UUID
    document_title: str
    source_ref: str
    chunk_index: int
    excerpt: str
    lexical_score: float
    vector_score: float
    combined_score: float


class DocumentSearchResponse(StrictModel):
    query: str
    retrieval_mode: str
    results: list[RetrievedChunkResponse]


# --- Exposure overview & explanation ---


class SupplierExposureSummary(StrictModel):
    supplier_id: UUID
    supplier_name: str
    country_code: str | None
    criticality: str
    substitutability: str
    open_po_count: int
    open_po_value: Decimal | None
    active_shipment_count: int
    delayed_shipment_count: int
    lowest_coverage_days: Decimal | None
    risk_flags: list[str]


class ExposureOverviewResponse(StrictModel):
    total_suppliers: int
    total_open_po_count: int
    total_open_po_value: Decimal | None
    delayed_shipment_count: int
    suppliers: list[SupplierExposureSummary]
    generated_at: datetime


class ExposureGapItem(StrictModel):
    entity_type: str
    entity_id: str
    missing_reason: str


class ExposureExplanationMatch(StrictModel):
    supplier_id: UUID
    supplier_name: str
    country_code: str | None
    criticality: str
    substitutability: str
    exposure_type: Literal["direct", "indirect"]
    confidence: Decimal
    reasons: list[str]
    open_po_count: int
    open_po_value: Decimal | None
    affected_sku_codes: list[str]
    active_contract_refs: list[str]
    customer_commitments_count: int
    customer_commitments_quantity: Decimal | None


class ExposureExplanationResponse(StrictModel):
    event_id: UUID
    event_title: str
    overall_confidence: Decimal
    lineage_formula: str
    matches: list[ExposureExplanationMatch]
    total_open_po_value: Decimal | None
    total_customer_commitment_quantity: Decimal | None
    gaps: list[ExposureGapItem]


# --- Monitoring ---


class MonitoringRuleCreateRequest(StrictModel):
    name: str = Field(min_length=1, max_length=120)
    rule_type: RuleTypeLiteral
    threshold: Decimal | None = None
    severity: SeverityLiteral = "medium"
    cooldown_seconds: int = Field(default=3600, ge=30, le=86400)
    params: dict[str, Any] = Field(default_factory=dict)
    enabled: bool = True


class MonitoringRuleUpdateRequest(StrictModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    severity: SeverityLiteral | None = None
    threshold: Decimal | None = None
    cooldown_seconds: int | None = Field(default=None, ge=30, le=86400)
    params: dict[str, Any] | None = None
    enabled: bool | None = None


class MonitoringRuleResponse(StrictModel):
    id: UUID
    name: str
    rule_type: str
    threshold: Decimal | None
    severity: str
    cooldown_seconds: int
    params: dict[str, Any]
    enabled: bool
    last_evaluated_at: datetime | None
    last_triggered_at: datetime | None
    created_at: datetime
    updated_at: datetime


class AlertResponse(StrictModel):
    id: UUID
    rule_id: UUID
    rule_name: str
    event_id: UUID | None
    investigation_id: UUID | None
    title: str
    message: str
    severity: str
    status: str
    dedup_key: str
    triggered_at: datetime
    acknowledged_at: datetime | None
    resolved_at: datetime | None
    metadata: dict[str, Any]


class NotificationResponse(StrictModel):
    id: UUID
    alert_id: UUID
    channel: str
    recipient: str | None
    status: str
    payload: dict[str, Any]
    error: str | None
    created_at: datetime
    sent_at: datetime | None


class MonitoringEvaluateRequest(StrictModel):
    event_id: UUID | None = None


class MonitoringEvaluateResponse(StrictModel):
    evaluated_rules: int
    triggered_alerts: int
    suppressed_duplicates: int
    alert_ids: list[UUID]
    evaluated_at: datetime


# --- ML predictions ---


class PredictionRequest(StrictModel):
    model_id: UUID | None = None
    entity_type: Literal["supplier", "sku", "purchase_order"] = "supplier"
    entity_id: str = Field(min_length=1, max_length=120)
    lead_time_days: float = Field(ge=0.0, le=365.0)
    on_time_rate: float = Field(ge=0.0, le=1.0)
    active_disruption: bool = False
    horizon_days: int = Field(default=14, ge=1, le=365)


class PredictionResponse(StrictModel):
    id: UUID
    model_version_id: UUID | None
    model_name: str
    model_version: str
    target: str
    entity_type: str
    entity_id: str
    predicted_probability: Decimal
    risk_category: str
    features: dict[str, Any]
    feature_version: str
    horizon_days: int
    validation_scope: str
    limitations: list[str]
    created_at: datetime


class StockoutPredictionRequest(StrictModel):
    model_id: UUID | None = None
    sku_id: str | None = Field(default=None, min_length=1, max_length=120)
    available_qty: float | None = Field(default=None, ge=0)
    avg_daily_demand: float | None = Field(default=None, ge=0)
    open_po_qty: float | None = Field(default=None, ge=0)
    next_po_expected_date: date | None = None
    safety_stock_days: float | None = Field(default=None, ge=0)
    reorder_point: float | None = Field(default=None, ge=0)
    supplier_lead_time_days: float | None = Field(default=None, ge=0, le=365)
    supplier_on_time_rate: float | None = Field(default=None, ge=0, le=1)
    supplier_delay_count: int | None = Field(default=None, ge=0)
    supplier_shipment_count: int | None = Field(default=None, ge=0)
    supplier_concentration: float | None = Field(default=None, ge=0, le=1)
    active_disruption: bool = False
    disruption_severity: Literal["none", "low", "medium", "high", "critical"] = "none"
    supplier_substitutable: bool | None = None
    reference_date: date | None = None


class StockoutFeatureContribution(StrictModel):
    feature: str
    contribution: float
    value: float | None


class StockoutPredictionResponse(StrictModel):
    id: UUID
    model_version_id: UUID | None
    sku_id: str | None
    horizon_7d_probability: float
    horizon_14d_probability: float
    horizon_30d_probability: float
    horizon_7d_risk: str
    horizon_14d_risk: str
    horizon_30d_risk: str
    feature_contributions: dict[str, list[StockoutFeatureContribution]]
    model_name: str
    model_version: str
    prediction_mode: str
    validation_scope: str
    predicted_at: datetime
    missing_inputs: list[str]
    data_quality_score: float
    confidence: str
    limitations: list[str]


# --- Reports ---


class ReportCatalogItem(StrictModel):
    key: str
    title: str
    description: str
    columns: list[str]


class ReportCatalogResponse(StrictModel):
    reports: list[ReportCatalogItem]


class ReportResponse(StrictModel):
    report_type: str
    title: str
    generated_at: datetime
    tenant_id: UUID
    data_scope: str
    columns: list[str]
    rows: list[dict[str, Any]]
    row_count: int
    lineage: dict[str, Any]
    limitations: list[str]
