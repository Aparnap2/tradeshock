"""v0.2 Supply Chain Decision Intelligence schema evolution (reversible).

Revision ID: 0006_v02_intelligence_platform
Revises: 0005_durable_rls_and_ratelimit
Create Date: 2026-12-24
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006_v02_intelligence_platform"
down_revision: str | Sequence[str] | None = "0005_durable_rls_and_ratelimit"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_JSONB = postgresql.JSONB(astext_type=sa.Text())

_NEW_RLS_TABLES: tuple[tuple[str, str], ...] = (
    ("business", "customers"),
    ("business", "customer_commitments"),
    ("business", "supplier_contracts"),
    ("business", "warehouses"),
    ("sources", "connector_runs"),
    ("evidence", "documents"),
    ("evidence", "document_chunks"),
    ("evidence", "chunk_embeddings"),
    ("monitoring", "rules"),
    ("monitoring", "alerts"),
    ("monitoring", "notifications"),
    ("ml", "predictions"),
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
    """Add v0.2 business context, connectors, RAG, monitoring, ML predictions, and progress."""
    op.execute("CREATE SCHEMA IF NOT EXISTS monitoring")

    # --- Business context entities ---
    op.create_table(
        "customers",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("identity.tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("normalized_name", sa.String(200), nullable=False),
        sa.Column("country_code", sa.String(2), nullable=True),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("tenant_id", "normalized_name", name="uq_customers_tenant_norm_name"),
        schema="business",
    )
    op.create_index("ix_customers_tenant_id", "customers", ["tenant_id"], schema="business")

    op.create_table(
        "warehouses",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("identity.tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("code", sa.String(32), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("country_code", sa.String(2), nullable=True),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("tenant_id", "code", name="uq_warehouses_tenant_code"),
        schema="business",
    )

    op.create_table(
        "supplier_contracts",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("identity.tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "supplier_id",
            sa.Uuid(),
            sa.ForeignKey("business.suppliers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("contract_ref", sa.String(80), nullable=False),
        sa.Column("annual_value", sa.Numeric(16, 4), nullable=True),
        sa.Column("currency", sa.String(3), nullable=True),
        sa.Column("lead_time_days", sa.Integer(), nullable=True),
        sa.Column("incoterm", sa.String(16), nullable=True),
        sa.Column("status", sa.String(24), nullable=False, server_default="active"),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("tenant_id", "contract_ref", name="uq_supplier_contracts_ref"),
        sa.CheckConstraint(
            "status IN ('active', 'expired', 'pending')", name="ck_supplier_contracts_status"
        ),
        schema="business",
    )
    op.create_index(
        "ix_supplier_contracts_supplier", "supplier_contracts", ["supplier_id"], schema="business"
    )

    op.create_table(
        "customer_commitments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("identity.tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "customer_id",
            sa.Uuid(),
            sa.ForeignKey("business.customers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "sku_id",
            sa.Uuid(),
            sa.ForeignKey("business.skus.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("quantity", sa.Numeric(14, 2), nullable=True),
        sa.Column("contracted_price", sa.Numeric(14, 4), nullable=True),
        sa.Column("currency", sa.String(3), nullable=True),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(24), nullable=False, server_default="open"),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "status IN ('open', 'fulfilled', 'cancelled')",
            name="ck_customer_commitments_status",
        ),
        sa.CheckConstraint("quantity IS NULL OR quantity > 0", name="ck_customer_commitments_qty"),
        schema="business",
    )
    op.create_index(
        "ix_customer_commitments_tenant_sku",
        "customer_commitments",
        ["tenant_id", "sku_id"],
        schema="business",
    )

    # --- Connector runs ---
    op.create_table(
        "connector_runs",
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
            sa.ForeignKey("sources.event_sources.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", sa.String(24), nullable=False, server_default="running"),
        sa.Column("fetched_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("accepted_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("duplicate_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("errors", _JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("correlation_id", sa.String(128), nullable=False),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        schema="sources",
    )
    op.create_index(
        "ix_connector_runs_tenant_source",
        "connector_runs",
        ["tenant_id", "source_id", "started_at"],
        schema="sources",
    )

    # --- Evidence documents / chunks / pgvector embeddings ---
    op.create_table(
        "documents",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("identity.tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(240), nullable=False),
        sa.Column("doc_type", sa.String(40), nullable=False, server_default="internal"),
        sa.Column("source_ref", sa.String(300), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("chunk_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("metadata", _JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("tenant_id", "content_hash", name="uq_documents_tenant_hash"),
        schema="evidence",
    )
    op.create_index(
        "ix_documents_tenant_type", "documents", ["tenant_id", "doc_type"], schema="evidence"
    )

    op.create_table(
        "document_chunks",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("identity.tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "document_id",
            sa.Uuid(),
            sa.ForeignKey("evidence.documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("token_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("document_id", "chunk_index", name="uq_document_chunks_doc_idx"),
        schema="evidence",
    )
    op.create_index(
        "ix_document_chunks_tenant_doc",
        "document_chunks",
        ["tenant_id", "document_id"],
        schema="evidence",
    )

    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute(
        """
        CREATE TABLE evidence.chunk_embeddings (
            chunk_id UUID PRIMARY KEY REFERENCES evidence.document_chunks(id) ON DELETE CASCADE,
            tenant_id UUID NOT NULL REFERENCES identity.tenants(id) ON DELETE CASCADE,
            embedding vector(384) NOT NULL,
            model VARCHAR(128) NOT NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    op.execute("CREATE INDEX ix_chunk_embeddings_tenant ON evidence.chunk_embeddings (tenant_id)")
    op.execute(
        "CREATE INDEX ix_chunk_embeddings_hnsw ON evidence.chunk_embeddings "
        "USING hnsw (embedding vector_cosine_ops)"
    )

    # --- Monitoring ---
    op.create_table(
        "rules",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("identity.tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("rule_type", sa.String(48), nullable=False),
        sa.Column("threshold", sa.Numeric(16, 4), nullable=True),
        sa.Column("severity", sa.String(16), nullable=False, server_default="medium"),
        sa.Column("cooldown_seconds", sa.Integer(), nullable=False, server_default="3600"),
        sa.Column("params", _JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("last_evaluated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_triggered_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.UniqueConstraint("tenant_id", "name", name="uq_monitoring_rules_tenant_name"),
        sa.CheckConstraint(
            "rule_type IN ('exposure_threshold','critical_supplier_region_event',"
            "'shipment_delay','inventory_below_safety','new_event_for_investigation')",
            name="ck_monitoring_rules_type",
        ),
        sa.CheckConstraint(
            "severity IN ('low','medium','high','critical')",
            name="ck_monitoring_rules_severity",
        ),
        schema="monitoring",
    )
    op.create_index(
        "ix_monitoring_rules_tenant_enabled",
        "rules",
        ["tenant_id", "enabled"],
        schema="monitoring",
    )

    op.create_table(
        "alerts",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("identity.tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "rule_id",
            sa.Uuid(),
            sa.ForeignKey("monitoring.rules.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "event_id",
            sa.Uuid(),
            sa.ForeignKey("events.events.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "investigation_id",
            sa.Uuid(),
            sa.ForeignKey("investigations.investigations.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("dedup_key", sa.String(200), nullable=False),
        sa.Column("suppression_key", sa.String(220), nullable=False),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False, server_default="medium"),
        sa.Column("status", sa.String(24), nullable=False, server_default="open"),
        sa.Column(
            "triggered_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "acknowledged_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("identity.users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("metadata", _JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.UniqueConstraint(
            "tenant_id", "suppression_key", name="uq_monitoring_alerts_suppression"
        ),
        sa.CheckConstraint(
            "status IN ('open','acknowledged','resolved','dismissed')",
            name="ck_monitoring_alerts_status",
        ),
        sa.CheckConstraint(
            "severity IN ('low','medium','high','critical')",
            name="ck_monitoring_alerts_severity",
        ),
        schema="monitoring",
    )
    op.create_index(
        "ix_monitoring_alerts_tenant_status",
        "alerts",
        ["tenant_id", "status"],
        schema="monitoring",
    )

    op.create_table(
        "notifications",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("identity.tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "alert_id",
            sa.Uuid(),
            sa.ForeignKey("monitoring.alerts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("channel", sa.String(24), nullable=False, server_default="in_app"),
        sa.Column("recipient", sa.String(200), nullable=True),
        sa.Column("status", sa.String(24), nullable=False, server_default="delivered"),
        sa.Column("payload", _JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "channel IN ('in_app','email')", name="ck_monitoring_notifications_channel"
        ),
        sa.CheckConstraint(
            "status IN ('queued','delivered','skipped','failed')",
            name="ck_monitoring_notifications_status",
        ),
        schema="monitoring",
    )
    op.create_index(
        "ix_monitoring_notifications_tenant_alert",
        "notifications",
        ["tenant_id", "alert_id"],
        schema="monitoring",
    )

    # --- ML predictions ---
    op.create_table(
        "predictions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("identity.tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "model_version_id",
            sa.Uuid(),
            sa.ForeignKey("ml.model_versions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("model_name", sa.String(120), nullable=False),
        sa.Column("model_version", sa.String(64), nullable=False),
        sa.Column("target", sa.String(64), nullable=False),
        sa.Column("entity_type", sa.String(40), nullable=False),
        sa.Column("entity_id", sa.String(120), nullable=False),
        sa.Column("predicted_probability", sa.Numeric(6, 4), nullable=False),
        sa.Column("risk_category", sa.String(24), nullable=False),
        sa.Column("features", _JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("feature_version", sa.String(32), nullable=False, server_default="v1"),
        sa.Column("horizon_days", sa.Integer(), nullable=False, server_default="14"),
        sa.Column(
            "validation_scope",
            sa.String(48),
            nullable=False,
            server_default="synthetic_validation_only",
        ),
        sa.Column("limitations", _JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "predicted_probability >= 0 AND predicted_probability <= 1",
            name="ck_ml_predictions_probability",
        ),
        schema="ml",
    )
    op.create_index(
        "ix_ml_predictions_tenant_created",
        "predictions",
        ["tenant_id", "created_at"],
        schema="ml",
    )

    # --- Column additions ---
    op.add_column(
        "event_sources",
        sa.Column(
            "connector_config", _JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")
        ),
        schema="sources",
    )
    op.add_column(
        "event_sources", sa.Column("last_error", sa.Text(), nullable=True), schema="sources"
    )
    op.add_column(
        "event_sources",
        sa.Column("consecutive_failures", sa.Integer(), nullable=False, server_default="0"),
        schema="sources",
    )

    op.add_column(
        "events",
        sa.Column("normalized_title", sa.String(300), nullable=False, server_default=""),
        schema="events",
    )
    op.add_column(
        "events", sa.Column("source_reliability", sa.Numeric(5, 2), nullable=True), schema="events"
    )
    op.add_column(
        "events",
        sa.Column("language", sa.String(8), nullable=False, server_default="en"),
        schema="events",
    )
    op.add_column(
        "events",
        sa.Column(
            "extraction_metadata", _JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")
        ),
        schema="events",
    )
    op.add_column(
        "events", sa.Column("external_id", sa.String(200), nullable=True), schema="events"
    )
    op.create_index(
        "ix_events_tenant_source", "events", ["tenant_id", "source_id"], schema="events"
    )

    op.add_column(
        "investigations",
        sa.Column("stage", sa.String(40), nullable=False, server_default="received"),
        schema="investigations",
    )
    op.add_column(
        "investigations",
        sa.Column("heartbeat_at", sa.DateTime(timezone=True), nullable=True),
        schema="investigations",
    )
    op.add_column(
        "investigations",
        sa.Column("engine_mode", sa.String(24), nullable=False, server_default="MOCK_LLM"),
        schema="investigations",
    )
    op.add_column(
        "investigations",
        sa.Column("failure_reason", sa.Text(), nullable=True),
        schema="investigations",
    )

    op.add_column(
        "evidence_items",
        sa.Column(
            "document_id",
            sa.Uuid(),
            sa.ForeignKey("evidence.documents.id", ondelete="SET NULL"),
            nullable=True,
        ),
        schema="evidence",
    )
    op.add_column(
        "evidence_items",
        sa.Column(
            "chunk_id",
            sa.Uuid(),
            sa.ForeignKey("evidence.document_chunks.id", ondelete="SET NULL"),
            nullable=True,
        ),
        schema="evidence",
    )
    op.add_column(
        "evidence_items",
        sa.Column("retrieval_score", sa.Numeric(6, 4), nullable=True),
        schema="evidence",
    )
    op.add_column(
        "evidence_items",
        sa.Column(
            "verification_status", sa.String(24), nullable=False, server_default="unverified"
        ),
        schema="evidence",
    )

    for schema, table in _NEW_RLS_TABLES:
        _enable_rls(schema, table)


def downgrade() -> None:
    """Remove v0.2 schema additions cleanly back to 0005."""
    for schema, table in reversed(_NEW_RLS_TABLES):
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{schema}_{table} ON {schema}.{table}")
        if table != "chunk_embeddings":
            op.execute(f"ALTER TABLE {schema}.{table} DISABLE ROW LEVEL SECURITY")

    op.drop_column("evidence_items", "verification_status", schema="evidence")
    op.drop_column("evidence_items", "retrieval_score", schema="evidence")
    op.drop_column("evidence_items", "chunk_id", schema="evidence")
    op.drop_column("evidence_items", "document_id", schema="evidence")

    op.drop_column("investigations", "failure_reason", schema="investigations")
    op.drop_column("investigations", "engine_mode", schema="investigations")
    op.drop_column("investigations", "heartbeat_at", schema="investigations")
    op.drop_column("investigations", "stage", schema="investigations")

    op.drop_index("ix_events_tenant_source", table_name="events", schema="events")
    op.drop_column("events", "external_id", schema="events")
    op.drop_column("events", "extraction_metadata", schema="events")
    op.drop_column("events", "language", schema="events")
    op.drop_column("events", "source_reliability", schema="events")
    op.drop_column("events", "normalized_title", schema="events")

    op.drop_column("event_sources", "consecutive_failures", schema="sources")
    op.drop_column("event_sources", "last_error", schema="sources")
    op.drop_column("event_sources", "connector_config", schema="sources")

    op.execute("DROP TABLE IF EXISTS evidence.chunk_embeddings")
    op.drop_table("predictions", schema="ml")
    op.drop_table("notifications", schema="monitoring")
    op.drop_table("alerts", schema="monitoring")
    op.drop_table("rules", schema="monitoring")
    op.drop_table("document_chunks", schema="evidence")
    op.drop_table("documents", schema="evidence")
    op.drop_table("connector_runs", schema="sources")
    op.drop_table("customer_commitments", schema="business")
    op.drop_table("supplier_contracts", schema="business")
    op.drop_table("warehouses", schema="business")
    op.drop_table("customers", schema="business")
    op.execute("DROP SCHEMA IF EXISTS monitoring CASCADE")
