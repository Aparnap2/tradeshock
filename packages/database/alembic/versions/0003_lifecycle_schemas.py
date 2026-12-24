"""Phases 2-8 lifecycle schemas migration (reversible).

Revision ID: 0003_lifecycle_schemas
Revises: 0002_supply_chain_domain
Create Date: 2026-12-24
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_lifecycle_schemas"
down_revision: str | Sequence[str] | None = "0002_supply_chain_domain"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_JSONB = postgresql.JSONB(astext_type=sa.Text())
_SCHEMAS = (
    "sources",
    "events",
    "investigations",
    "evidence",
    "scenarios",
    "recommendations",
    "actions",
    "ml",
)


def upgrade() -> None:
    """Create schemas and tables for event intelligence through ML registry."""
    for schema in _SCHEMAS:
        op.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")

    op.create_table(
        "event_sources",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("identity.tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("source_type", sa.String(32), nullable=False, server_default="http_json"),
        sa.Column("endpoint_url", sa.Text(), nullable=True),
        sa.Column("reliability_score", sa.Numeric(5, 2), nullable=False, server_default="0.70"),
        sa.Column("license_note", sa.String(200), nullable=False, server_default="synthetic"),
        sa.Column("last_polled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(24), nullable=False, server_default="active"),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("tenant_id", "name", name="uq_event_sources_tenant_name"),
        schema="sources",
    )

    op.create_table(
        "events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("identity.tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "source_id",
            sa.Uuid(),
            sa.ForeignKey("sources.event_sources.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("sanitized_body", sa.Text(), nullable=False),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False, server_default="medium"),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "retrieved_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("countries", _JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("port_codes", _JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("keywords", _JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column(
            "prompt_injection_suspected",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("duplicate_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("review_status", sa.String(24), nullable=False, server_default="unreviewed"),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("tenant_id", "fingerprint", name="uq_events_tenant_fingerprint"),
        sa.CheckConstraint(
            "category IN ('geopolitical','weather','logistics','regulatory',"
            "'financial','operational')",
            name="ck_events_category",
        ),
        sa.CheckConstraint(
            "severity IN ('low','medium','high','critical')", name="ck_events_severity"
        ),
        schema="events",
    )

    op.create_table(
        "investigations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("identity.tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "event_id",
            sa.Uuid(),
            sa.ForeignKey("events.events.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", sa.String(32), nullable=False, server_default="triggered"),
        sa.Column("thread_id", sa.String(128), nullable=False, unique=True),
        sa.Column("confidence", sa.Numeric(5, 2), nullable=False, server_default="0.00"),
        sa.Column("has_conflicts", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("budget_tokens", sa.Integer(), nullable=False, server_default="2000"),
        sa.Column("tokens_used", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("steps_executed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("summary", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "exposure_snapshot", _JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")
        ),
        sa.Column("trace_log", _JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        schema="investigations",
    )

    op.create_table(
        "evidence_items",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("identity.tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "investigation_id",
            sa.Uuid(),
            sa.ForeignKey("investigations.investigations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("source_type", sa.String(32), nullable=False),
        sa.Column("source_ref", sa.String(200), nullable=False),
        sa.Column("excerpt", sa.Text(), nullable=False),
        sa.Column("claim_type", sa.String(24), nullable=False, server_default="fact"),
        sa.Column("reliability_score", sa.Numeric(5, 2), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("conflicts_with_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        schema="evidence",
    )

    op.create_table(
        "scenario_runs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("identity.tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "investigation_id",
            sa.Uuid(),
            sa.ForeignKey("investigations.investigations.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("formula_version", sa.String(32), nullable=False),
        sa.Column("inputs_snapshot", _JSONB, nullable=False),
        sa.Column("outputs_snapshot", _JSONB, nullable=False),
        sa.Column("missing_inputs", _JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        schema="scenarios",
    )

    op.create_table(
        "recommendations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("identity.tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "investigation_id",
            sa.Uuid(),
            sa.ForeignKey("investigations.investigations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("option_key", sa.String(64), nullable=False),
        sa.Column("title", sa.String(240), nullable=False),
        sa.Column("action_type", sa.String(64), nullable=False),
        sa.Column("weighted_score", sa.Numeric(6, 4), nullable=False),
        sa.Column("estimated_cost_usd", sa.Numeric(14, 2), nullable=True),
        sa.Column("time_to_effect_days", sa.Integer(), nullable=False),
        sa.Column("trade_offs", _JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("preconditions", _JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column(
            "requires_approval", sa.Boolean(), nullable=False, server_default=sa.text("true")
        ),
        sa.Column("decision_status", sa.String(24), nullable=False, server_default="proposed"),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("lineage", _JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        schema="recommendations",
    )

    op.create_table(
        "action_requests",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("identity.tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "recommendation_id",
            sa.Uuid(),
            sa.ForeignKey("recommendations.recommendations.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("action_type", sa.String(64), nullable=False),
        sa.Column("payload", _JSONB, nullable=False),
        sa.Column("payload_hash", sa.String(64), nullable=False),
        sa.Column("idempotency_key", sa.String(128), nullable=False),
        sa.Column("approval_status", sa.String(24), nullable=False, server_default="pending"),
        sa.Column(
            "approved_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("identity.users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("approved_payload_hash", sa.String(64), nullable=True),
        sa.Column("approval_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("execution_status", sa.String(24), nullable=False, server_default="not_started"),
        sa.Column("dry_run", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "execution_result", _JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")
        ),
        sa.Column(
            "verification_status", sa.String(24), nullable=False, server_default="unverified"
        ),
        sa.Column(
            "verification_evidence", _JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")
        ),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("tenant_id", "idempotency_key", name="uq_actions_tenant_idem"),
        schema="actions",
    )

    op.create_table(
        "model_versions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("model_name", sa.String(120), nullable=False),
        sa.Column("version", sa.String(32), nullable=False),
        sa.Column("algorithm", sa.String(64), nullable=False),
        sa.Column(
            "validation_scope",
            sa.String(48),
            nullable=False,
            server_default="synthetic_validation_only",
        ),
        sa.Column("dataset_version", sa.String(64), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="candidate"),
        sa.Column("metrics", _JSONB, nullable=False),
        sa.Column("limitations", _JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column(
            "promoted_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("identity.users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("promoted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("model_name", "version", name="uq_ml_model_name_version"),
        sa.CheckConstraint(
            "status IN ('candidate', 'promoted', 'retired', 'rejected')",
            name="ck_ml_model_status",
        ),
        schema="ml",
    )


def downgrade() -> None:
    """Drop lifecycle tables and schemas cleanly."""
    for schema, table in (
        ("ml", "model_versions"),
        ("actions", "action_requests"),
        ("recommendations", "recommendations"),
        ("scenarios", "scenario_runs"),
        ("evidence", "evidence_items"),
        ("investigations", "investigations"),
        ("events", "events"),
        ("sources", "event_sources"),
    ):
        op.drop_table(table, schema=schema)
    for schema in reversed(_SCHEMAS):
        op.execute(f"DROP SCHEMA IF EXISTS {schema}")
