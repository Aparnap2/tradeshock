"""v0.3 real-world engine: corroboration, polling leases, embedding model, action dispatch.

Revision ID: 0007_v03_real_world_engine
Revises: 0006_v02_intelligence_platform
Create Date: 2026-12-24
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007_v03_real_world_engine"
down_revision: str | Sequence[str] | None = "0006_v02_intelligence_platform"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_JSONB = postgresql.JSONB(astext_type=sa.Text())

_NEW_RLS_TABLES: tuple[tuple[str, str], ...] = (
    ("events", "event_corroborations"),
    ("actions", "action_dispatches"),
)


def _enable_rls(schema: str, table: str) -> None:
    op.execute(f"ALTER TABLE {schema}.{table} ENABLE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY tenant_isolation_{schema}_{table} ON {schema}.{table} "
        "USING (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid) "
        "WITH CHECK ("
        "tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid"
        ")"
    )


def upgrade() -> None:
    """Add v0.3 corroboration, scheduled polling, semantic model, and dispatch outbox schema."""
    # --- Event corroboration fields ---
    op.add_column(
        "events",
        sa.Column(
            "corroboration_status",
            sa.String(24),
            nullable=False,
            server_default="single_source",
        ),
        schema="events",
    )
    op.add_column(
        "events",
        sa.Column(
            "independent_source_count",
            sa.Integer(),
            nullable=False,
            server_default="1",
        ),
        schema="events",
    )
    op.add_column(
        "events",
        sa.Column("corroboration_score", sa.Numeric(5, 4), nullable=True),
        schema="events",
    )

    op.create_table(
        "event_corroborations",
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
        sa.Column(
            "source_id",
            sa.Uuid(),
            sa.ForeignKey("sources.event_sources.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("source_key", sa.String(255), nullable=False),
        sa.Column("source_domain", sa.String(255), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("observed_title", sa.String(300), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reliability_score", sa.Numeric(5, 2), nullable=False),
        sa.Column("similarity_score", sa.Numeric(6, 4), nullable=False),
        sa.Column("match_kind", sa.String(24), nullable=False, server_default="origin"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint(
            "tenant_id",
            "event_id",
            "source_key",
            name="uq_event_corroborations_tenant_event_source",
        ),
        schema="events",
    )
    op.create_index(
        "ix_event_corroborations_event",
        "event_corroborations",
        ["tenant_id", "event_id"],
        schema="events",
    )

    # --- Scheduled polling and lease fields on sources ---
    op.add_column(
        "event_sources",
        sa.Column("poll_interval_seconds", sa.Integer(), nullable=True),
        schema="sources",
    )
    op.add_column(
        "event_sources",
        sa.Column("next_poll_at", sa.DateTime(timezone=True), nullable=True),
        schema="sources",
    )
    op.add_column(
        "event_sources",
        sa.Column("poll_lease_owner", sa.String(128), nullable=True),
        schema="sources",
    )
    op.add_column(
        "event_sources",
        sa.Column("poll_lease_expires_at", sa.DateTime(timezone=True), nullable=True),
        schema="sources",
    )
    op.create_index(
        "ix_event_sources_due",
        "event_sources",
        ["status", "next_poll_at"],
        schema="sources",
    )

    # --- Connector run provenance and corroboration counts ---
    op.add_column(
        "connector_runs",
        sa.Column(
            "trigger_mode",
            sa.String(24),
            nullable=False,
            server_default="manual",
        ),
        schema="sources",
    )
    op.add_column(
        "connector_runs",
        sa.Column(
            "corroborated_count",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        schema="sources",
    )

    # --- Document embedding model provenance ---
    op.add_column(
        "documents",
        sa.Column(
            "embedding_model",
            sa.String(64),
            nullable=False,
            server_default="hash-bow-v1",
        ),
        schema="evidence",
    )

    # --- Governed action dispatch outbox ---
    op.create_table(
        "action_dispatches",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("identity.tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "action_id",
            sa.Uuid(),
            sa.ForeignKey("actions.action_requests.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("idempotency_key", sa.String(128), nullable=False),
        sa.Column("target_url", sa.Text(), nullable=False),
        sa.Column("payload_hash", sa.String(64), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="pending"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("lease_owner", sa.String(128), nullable=True),
        sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_status_code", sa.Integer(), nullable=True),
        sa.Column("receipt_id", sa.String(128), nullable=True),
        sa.Column(
            "response_json",
            _JSONB,
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("last_error", sa.Text(), nullable=True),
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
        sa.Column("dispatched_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('pending','dispatching','sent','verified','failed')",
            name="ck_action_dispatches_status",
        ),
        sa.UniqueConstraint(
            "tenant_id",
            "idempotency_key",
            name="uq_action_dispatches_tenant_idem",
        ),
        schema="actions",
    )
    op.create_index(
        "ix_action_dispatches_tenant_action",
        "action_dispatches",
        ["tenant_id", "action_id"],
        schema="actions",
    )
    op.create_index(
        "ix_action_dispatches_status",
        "action_dispatches",
        ["status"],
        schema="actions",
    )

    for schema, table in _NEW_RLS_TABLES:
        _enable_rls(schema, table)


def downgrade() -> None:
    """Remove v0.3 schema additions cleanly back to 0006."""
    for schema, table in reversed(_NEW_RLS_TABLES):
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{schema}_{table} ON {schema}.{table}")
        op.execute(f"ALTER TABLE {schema}.{table} DISABLE ROW LEVEL SECURITY")

    op.drop_index("ix_action_dispatches_status", table_name="action_dispatches", schema="actions")
    op.drop_index(
        "ix_action_dispatches_tenant_action", table_name="action_dispatches", schema="actions"
    )
    op.drop_table("action_dispatches", schema="actions")

    op.drop_column("documents", "embedding_model", schema="evidence")

    op.drop_column("connector_runs", "corroborated_count", schema="sources")
    op.drop_column("connector_runs", "trigger_mode", schema="sources")

    op.drop_index("ix_event_sources_due", table_name="event_sources", schema="sources")
    op.drop_column("event_sources", "poll_lease_expires_at", schema="sources")
    op.drop_column("event_sources", "poll_lease_owner", schema="sources")
    op.drop_column("event_sources", "next_poll_at", schema="sources")
    op.drop_column("event_sources", "poll_interval_seconds", schema="sources")

    op.drop_index(
        "ix_event_corroborations_event", table_name="event_corroborations", schema="events"
    )
    op.drop_table("event_corroborations", schema="events")

    op.drop_column("events", "corroboration_score", schema="events")
    op.drop_column("events", "independent_source_count", schema="events")
    op.drop_column("events", "corroboration_status", schema="events")
