"""Qualification Cycle 2: durable LangGraph checkpoints, fail-closed RLS, DB rate limits.

Revision ID: 0005_durable_rls_and_ratelimit
Revises: 0004_hardening_constraints
Create Date: 2026-12-24
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_durable_rls_and_ratelimit"
down_revision: str | Sequence[str] | None = "0004_hardening_constraints"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_RLS_TABLES: tuple[tuple[str, str], ...] = (
    ("business", "suppliers"),
    ("business", "purchase_orders"),
    ("business", "inventory_positions"),
    ("sources", "event_sources"),
    ("events", "events"),
    ("investigations", "investigations"),
    ("evidence", "evidence_items"),
    ("scenarios", "scenario_runs"),
    ("recommendations", "recommendations"),
    ("actions", "action_requests"),
)


def upgrade() -> None:
    """Create durable LangGraph checkpoint tables, DB rate limits, and tenant RLS policies."""
    op.create_table(
        "langgraph_checkpoints",
        sa.Column("thread_id", sa.String(160), primary_key=True, nullable=False),
        sa.Column("checkpoint_ns", sa.String(160), primary_key=True, nullable=False),
        sa.Column("checkpoint_id", sa.String(160), primary_key=True, nullable=False),
        sa.Column("parent_checkpoint_id", sa.String(160), nullable=True),
        sa.Column("checkpoint_type", sa.String(64), nullable=False),
        sa.Column("checkpoint_blob", sa.LargeBinary(), nullable=False),
        sa.Column("metadata_type", sa.String(64), nullable=False),
        sa.Column("metadata_blob", sa.LargeBinary(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        schema="investigations",
    )
    op.create_index(
        "ix_lg_checkpoints_thread_ns",
        "langgraph_checkpoints",
        ["thread_id", "checkpoint_ns"],
        schema="investigations",
    )

    op.create_table(
        "langgraph_writes",
        sa.Column("thread_id", sa.String(160), primary_key=True, nullable=False),
        sa.Column("checkpoint_ns", sa.String(160), primary_key=True, nullable=False),
        sa.Column("checkpoint_id", sa.String(160), primary_key=True, nullable=False),
        sa.Column("task_id", sa.String(160), primary_key=True, nullable=False),
        sa.Column("idx", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("channel", sa.String(160), nullable=False),
        sa.Column("value_type", sa.String(64), nullable=False),
        sa.Column("value_blob", sa.LargeBinary(), nullable=False),
        schema="investigations",
    )

    op.create_table(
        "rate_limit_buckets",
        sa.Column("bucket_key", sa.String(255), primary_key=True, nullable=False),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="1"),
        sa.CheckConstraint("attempt_count >= 0", name="ck_rl_attempt_nonneg"),
        schema="observability",
    )

    # Enable fail-closed PostgreSQL RLS on tenant-owned tables (enforced for non-owner roles).
    for schema, table in _RLS_TABLES:
        op.execute(f"ALTER TABLE {schema}.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY tenant_isolation_{schema}_{table} ON {schema}.{table} "
            "USING (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid) "
            "WITH CHECK ("
            "tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid"
            ")"
        )


def downgrade() -> None:
    """Remove RLS policies, DB rate-limit table, and durable checkpoint tables."""
    for schema, table in reversed(_RLS_TABLES):
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{schema}_{table} ON {schema}.{table}")
        op.execute(f"ALTER TABLE {schema}.{table} DISABLE ROW LEVEL SECURITY")
    op.drop_table("rate_limit_buckets", schema="observability")
    op.drop_table("langgraph_writes", schema="investigations")
    op.drop_table("langgraph_checkpoints", schema="investigations")
