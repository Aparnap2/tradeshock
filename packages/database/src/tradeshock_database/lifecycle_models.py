"""SQLAlchemy 2 ORM models for Phases 2-8 lifecycle schemas."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from tradeshock_database.models import Base, JsonPayload


class EventSourceModel(Base):
    __tablename__ = "event_sources"
    __table_args__ = (
        UniqueConstraint("tenant_id", "name", name="uq_event_sources_tenant_name"),
        {"schema": "sources"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity.tenants.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False, default="http_json")
    endpoint_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    reliability_score: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("0.70")
    )
    license_note: Mapped[str] = mapped_column(String(200), nullable=False, default="synthetic")
    last_polled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active")
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    connector_config: Mapped[dict[str, Any]] = mapped_column(
        JsonPayload, nullable=False, default=dict
    )
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    consecutive_failures: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    poll_interval_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    next_poll_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    poll_lease_owner: Mapped[str | None] = mapped_column(String(128), nullable=True)
    poll_lease_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ConnectorRunModel(Base):
    """Persisted source synchronization attempt with health counters and errors."""

    __tablename__ = "connector_runs"
    __table_args__ = (
        Index("ix_connector_runs_tenant_source", "tenant_id", "source_id", "started_at"),
        {"schema": "sources"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity.tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_id: Mapped[UUID] = mapped_column(
        ForeignKey("sources.event_sources.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="running")
    fetched_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    accepted_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duplicate_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    errors_json: Mapped[list[dict[str, Any]]] = mapped_column(
        "errors", JsonPayload, nullable=False, default=list
    )
    trigger_mode: Mapped[str] = mapped_column(String(24), nullable=False, default="manual")
    corroborated_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    correlation_id: Mapped[str] = mapped_column(String(128), nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class EventModel(Base):
    __tablename__ = "events"
    __table_args__ = (
        UniqueConstraint("tenant_id", "fingerprint", name="uq_events_tenant_fingerprint"),
        Index("ix_events_tenant_category", "tenant_id", "category"),
        CheckConstraint(
            "category IN ('geopolitical','weather','logistics','regulatory',"
            "'financial','operational')",
            name="ck_events_category",
        ),
        CheckConstraint(
            "severity IN ('low','medium','high','critical')",
            name="ck_events_severity",
        ),
        {"schema": "events"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity.tenants.id", ondelete="CASCADE"), nullable=False
    )
    source_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("sources.event_sources.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    sanitized_body: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    retrieved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    countries: Mapped[list[str]] = mapped_column(JsonPayload, nullable=False, default=list)
    port_codes: Mapped[list[str]] = mapped_column(JsonPayload, nullable=False, default=list)
    keywords: Mapped[list[str]] = mapped_column(JsonPayload, nullable=False, default=list)
    prompt_injection_suspected: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    duplicate_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    review_status: Mapped[str] = mapped_column(String(24), nullable=False, default="unreviewed")
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    normalized_title: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    source_reliability: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    language: Mapped[str] = mapped_column(String(8), nullable=False, default="en")
    extraction_metadata: Mapped[dict[str, Any]] = mapped_column(
        JsonPayload, nullable=False, default=dict
    )
    external_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    corroboration_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="single_source"
    )
    independent_source_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    corroboration_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class EventCorroborationModel(Base):
    """Independent publication observation supporting a canonical event."""

    __tablename__ = "event_corroborations"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "event_id",
            "source_key",
            name="uq_event_corroborations_tenant_event_source",
        ),
        Index("ix_event_corroborations_event", "tenant_id", "event_id"),
        {"schema": "events"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity.tenants.id", ondelete="CASCADE"), nullable=False
    )
    event_id: Mapped[UUID] = mapped_column(
        ForeignKey("events.events.id", ondelete="CASCADE"), nullable=False
    )
    source_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("sources.event_sources.id", ondelete="SET NULL"), nullable=True
    )
    source_key: Mapped[str] = mapped_column(String(255), nullable=False)
    source_domain: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    observed_title: Mapped[str] = mapped_column(String(300), nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reliability_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    similarity_score: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    match_kind: Mapped[str] = mapped_column(String(24), nullable=False, default="origin")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class InvestigationModel(Base):
    __tablename__ = "investigations"
    __table_args__ = (
        UniqueConstraint("tenant_id", "event_id", name="uq_investigations_tenant_event"),
        Index("ix_investigations_tenant_status", "tenant_id", "status"),
        {"schema": "investigations"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity.tenants.id", ondelete="CASCADE"), nullable=False
    )
    event_id: Mapped[UUID] = mapped_column(
        ForeignKey("events.events.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="triggered")
    thread_id: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    confidence: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("0.00")
    )
    has_conflicts: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    budget_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=2000)
    tokens_used: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    steps_executed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    exposure_snapshot: Mapped[dict[str, Any]] = mapped_column(
        JsonPayload, nullable=False, default=dict
    )
    trace_log: Mapped[list[dict[str, Any]]] = mapped_column(
        JsonPayload, nullable=False, default=list
    )
    stage: Mapped[str] = mapped_column(String(40), nullable=False, default="received")
    lifecycle_phase: Mapped[str] = mapped_column(
        String(32), nullable=False, default="detected", server_default="detected"
    )
    lifecycle_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    engine_mode: Mapped[str] = mapped_column(String(24), nullable=False, default="MOCK_LLM")
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class DocumentModel(Base):
    """Tenant-scoped evidence document for grounded retrieval (RAG)."""

    __tablename__ = "documents"
    __table_args__ = (
        UniqueConstraint("tenant_id", "content_hash", name="uq_documents_tenant_hash"),
        Index("ix_documents_tenant_type", "tenant_id", "doc_type"),
        {"schema": "evidence"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity.tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    doc_type: Mapped[str] = mapped_column(String(40), nullable=False, default="internal")
    source_ref: Mapped[str] = mapped_column(String(300), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    chunk_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    embedding_model: Mapped[str] = mapped_column(String(64), nullable=False, default="hash-bow-v1")
    doc_metadata: Mapped[dict[str, Any]] = mapped_column(
        "metadata", JsonPayload, nullable=False, default=dict
    )
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class DocumentChunkModel(Base):
    """Deterministic chunk of a tenant evidence document with citation hash."""

    __tablename__ = "document_chunks"
    __table_args__ = (
        UniqueConstraint("document_id", "chunk_index", name="uq_document_chunks_doc_idx"),
        Index("ix_document_chunks_tenant_doc", "tenant_id", "document_id"),
        {"schema": "evidence"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity.tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_id: Mapped[UUID] = mapped_column(
        ForeignKey("evidence.documents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    token_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class EvidenceItemModel(Base):
    __tablename__ = "evidence_items"
    __table_args__ = (
        Index("ix_evidence_inv", "tenant_id", "investigation_id"),
        {"schema": "evidence"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity.tenants.id", ondelete="CASCADE"), nullable=False
    )
    investigation_id: Mapped[UUID] = mapped_column(
        ForeignKey("investigations.investigations.id", ondelete="CASCADE"), nullable=False
    )
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    source_ref: Mapped[str] = mapped_column(String(200), nullable=False)
    excerpt: Mapped[str] = mapped_column(Text, nullable=False)
    claim_type: Mapped[str] = mapped_column(String(24), nullable=False, default="fact")
    reliability_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    conflicts_with_id: Mapped[UUID | None] = mapped_column(nullable=True)
    document_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("evidence.documents.id", ondelete="SET NULL"), nullable=True
    )
    chunk_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("evidence.document_chunks.id", ondelete="SET NULL"), nullable=True
    )
    retrieval_score: Mapped[Decimal | None] = mapped_column(Numeric(6, 4), nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="unverified"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ScenarioRunModel(Base):
    __tablename__ = "scenario_runs"
    __table_args__ = ({"schema": "scenarios"},)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity.tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    investigation_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("investigations.investigations.id", ondelete="SET NULL"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    formula_version: Mapped[str] = mapped_column(String(32), nullable=False)
    inputs_snapshot: Mapped[dict[str, Any]] = mapped_column(JsonPayload, nullable=False)
    outputs_snapshot: Mapped[dict[str, Any]] = mapped_column(JsonPayload, nullable=False)
    missing_inputs: Mapped[list[str]] = mapped_column(JsonPayload, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class RecommendationModel(Base):
    __tablename__ = "recommendations"
    __table_args__ = ({"schema": "recommendations"},)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity.tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    investigation_id: Mapped[UUID] = mapped_column(
        ForeignKey("investigations.investigations.id", ondelete="CASCADE"), nullable=False
    )
    option_key: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    action_type: Mapped[str] = mapped_column(String(64), nullable=False)
    weighted_score: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    estimated_cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    time_to_effect_days: Mapped[int] = mapped_column(Integer, nullable=False)
    trade_offs: Mapped[list[str]] = mapped_column(JsonPayload, nullable=False, default=list)
    preconditions: Mapped[list[str]] = mapped_column(JsonPayload, nullable=False, default=list)
    requires_approval: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    decision_status: Mapped[str] = mapped_column(String(24), nullable=False, default="proposed")
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    lineage: Mapped[dict[str, Any]] = mapped_column(JsonPayload, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ActionRequestModel(Base):
    __tablename__ = "action_requests"
    __table_args__ = (
        UniqueConstraint("tenant_id", "idempotency_key", name="uq_actions_tenant_idem"),
        {"schema": "actions"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity.tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    recommendation_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("recommendations.recommendations.id", ondelete="SET NULL"), nullable=True
    )
    action_type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JsonPayload, nullable=False)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    approval_status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    approved_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("identity.users.id", ondelete="SET NULL"), nullable=True
    )
    approved_payload_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    approval_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    execution_status: Mapped[str] = mapped_column(String(24), nullable=False, default="not_started")
    dry_run: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    execution_result: Mapped[dict[str, Any]] = mapped_column(
        JsonPayload, nullable=False, default=dict
    )
    verification_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="unverified"
    )
    verification_evidence: Mapped[dict[str, Any]] = mapped_column(
        JsonPayload, nullable=False, default=dict
    )
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ActionDispatchModel(Base):
    """Idempotent outbound HTTP dispatch record for an approved action."""

    __tablename__ = "action_dispatches"
    __table_args__ = (
        UniqueConstraint("tenant_id", "idempotency_key", name="uq_action_dispatches_tenant_idem"),
        CheckConstraint(
            "status IN ('pending','dispatching','sent','verified','failed')",
            name="ck_action_dispatches_status",
        ),
        Index("ix_action_dispatches_tenant_action", "tenant_id", "action_id"),
        Index("ix_action_dispatches_status", "status"),
        {"schema": "actions"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity.tenants.id", ondelete="CASCADE"), nullable=False
    )
    action_id: Mapped[UUID] = mapped_column(
        ForeignKey("actions.action_requests.id", ondelete="CASCADE"), nullable=False
    )
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    target_url: Mapped[str] = mapped_column(Text, nullable=False)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    lease_owner: Mapped[str | None] = mapped_column(String(128), nullable=True)
    lease_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    receipt_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    response_json: Mapped[dict[str, Any]] = mapped_column(JsonPayload, nullable=False, default=dict)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class MLModelVersionModel(Base):
    __tablename__ = "model_versions"
    __table_args__ = (
        UniqueConstraint("model_name", "version", name="uq_ml_model_name_version"),
        CheckConstraint(
            "status IN ('candidate', 'promoted', 'retired', 'rejected')",
            name="ck_ml_model_status",
        ),
        {"schema": "ml"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("identity.tenants.id", ondelete="CASCADE"), nullable=True, index=True
    )
    model_name: Mapped[str] = mapped_column(String(120), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    algorithm: Mapped[str] = mapped_column(String(64), nullable=False)
    validation_scope: Mapped[str] = mapped_column(
        String(48), nullable=False, default="synthetic_validation_only"
    )
    dataset_version: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="candidate")
    metrics: Mapped[dict[str, Any]] = mapped_column(JsonPayload, nullable=False)
    limitations: Mapped[list[str]] = mapped_column(JsonPayload, nullable=False, default=list)
    promoted_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("identity.users.id", ondelete="SET NULL"), nullable=True
    )
    promoted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class MonitoringRuleModel(Base):
    """Tenant-configurable proactive monitoring rule."""

    __tablename__ = "rules"
    __table_args__ = (
        UniqueConstraint("tenant_id", "name", name="uq_monitoring_rules_tenant_name"),
        CheckConstraint(
            "rule_type IN ('exposure_threshold','critical_supplier_region_event',"
            "'shipment_delay','inventory_below_safety','new_event_for_investigation')",
            name="ck_monitoring_rules_type",
        ),
        CheckConstraint(
            "severity IN ('low','medium','high','critical')",
            name="ck_monitoring_rules_severity",
        ),
        Index("ix_monitoring_rules_tenant_enabled", "tenant_id", "enabled"),
        {"schema": "monitoring"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity.tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    rule_type: Mapped[str] = mapped_column(String(48), nullable=False)
    threshold: Mapped[Decimal | None] = mapped_column(Numeric(16, 4), nullable=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    cooldown_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=3600)
    params: Mapped[dict[str, Any]] = mapped_column(JsonPayload, nullable=False, default=dict)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_evaluated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_triggered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class MonitoringAlertModel(Base):
    """Persisted alert generated by a monitoring rule evaluation."""

    __tablename__ = "alerts"
    __table_args__ = (
        UniqueConstraint("tenant_id", "suppression_key", name="uq_monitoring_alerts_suppression"),
        Index("ix_monitoring_alerts_tenant_status", "tenant_id", "status"),
        CheckConstraint(
            "status IN ('open','acknowledged','resolved','dismissed')",
            name="ck_monitoring_alerts_status",
        ),
        CheckConstraint(
            "severity IN ('low','medium','high','critical')",
            name="ck_monitoring_alerts_severity",
        ),
        {"schema": "monitoring"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity.tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    rule_id: Mapped[UUID] = mapped_column(
        ForeignKey("monitoring.rules.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("events.events.id", ondelete="SET NULL"), nullable=True
    )
    investigation_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("investigations.investigations.id", ondelete="SET NULL"), nullable=True
    )
    dedup_key: Mapped[str] = mapped_column(String(200), nullable=False)
    suppression_key: Mapped[str] = mapped_column(String(220), nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="open")
    triggered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    acknowledged_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("identity.users.id", ondelete="SET NULL"), nullable=True
    )
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    alert_metadata: Mapped[dict[str, Any]] = mapped_column(
        "metadata", JsonPayload, nullable=False, default=dict
    )


class MonitoringNotificationModel(Base):
    """Extensible notification delivery record for an alert."""

    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_monitoring_notifications_tenant_alert", "tenant_id", "alert_id"),
        CheckConstraint(
            "channel IN ('in_app','email')", name="ck_monitoring_notifications_channel"
        ),
        CheckConstraint(
            "status IN ('queued','delivered','skipped','failed')",
            name="ck_monitoring_notifications_status",
        ),
        {"schema": "monitoring"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity.tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    alert_id: Mapped[UUID] = mapped_column(
        ForeignKey("monitoring.alerts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    channel: Mapped[str] = mapped_column(String(24), nullable=False, default="in_app")
    recipient: Mapped[str | None] = mapped_column(String(200), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="delivered")
    payload: Mapped[dict[str, Any]] = mapped_column(JsonPayload, nullable=False, default=dict)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class MLPredictionModel(Base):
    """Versioned prediction persisted with explicit limitations and feature lineage."""

    __tablename__ = "predictions"
    __table_args__ = (
        Index("ix_ml_predictions_tenant_created", "tenant_id", "created_at"),
        CheckConstraint(
            "predicted_probability >= 0 AND predicted_probability <= 1",
            name="ck_ml_predictions_probability",
        ),
        {"schema": "ml"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity.tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    model_version_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("ml.model_versions.id", ondelete="SET NULL"), nullable=True
    )
    model_name: Mapped[str] = mapped_column(String(120), nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), nullable=False)
    target: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(40), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(120), nullable=False)
    predicted_probability: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    risk_category: Mapped[str] = mapped_column(String(24), nullable=False)
    features: Mapped[dict[str, Any]] = mapped_column(JsonPayload, nullable=False, default=dict)
    feature_version: Mapped[str] = mapped_column(String(32), nullable=False, default="v1")
    horizon_days: Mapped[int] = mapped_column(Integer, nullable=False, default=14)
    validation_scope: Mapped[str] = mapped_column(
        String(48), nullable=False, default="synthetic_validation_only"
    )
    limitations: Mapped[list[str]] = mapped_column(JsonPayload, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
