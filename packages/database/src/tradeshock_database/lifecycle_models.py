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
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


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
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class InvestigationModel(Base):
    __tablename__ = "investigations"
    __table_args__ = (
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
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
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
