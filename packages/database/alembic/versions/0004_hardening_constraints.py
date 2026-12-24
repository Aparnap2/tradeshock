"""Phase 12 hardening: tenant-scope ML registry and enforce numeric CHECK constraints.

Revision ID: 0004_hardening_constraints
Revises: 0003_lifecycle_schemas
Create Date: 2026-12-24
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_hardening_constraints"
down_revision: str | Sequence[str] | None = "0003_lifecycle_schemas"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add tenant_id to ml.model_versions and non-negative numeric CHECK constraints."""
    op.add_column(
        "model_versions",
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("identity.tenants.id", ondelete="CASCADE"),
            nullable=True,
        ),
        schema="ml",
    )
    op.create_index("ix_ml_model_versions_tenant_id", "model_versions", ["tenant_id"], schema="ml")

    op.create_check_constraint(
        "ck_suppliers_on_time_rate",
        "suppliers",
        "on_time_rate IS NULL OR (on_time_rate >= 0 AND on_time_rate <= 1)",
        schema="business",
    )
    op.create_check_constraint(
        "ck_suppliers_lead_time_nonneg",
        "suppliers",
        "avg_lead_time_days IS NULL OR avg_lead_time_days >= 0",
        schema="business",
    )
    op.create_check_constraint(
        "ck_po_qty_nonneg",
        "purchase_orders",
        "quantity IS NULL OR quantity > 0",
        schema="business",
    )
    op.create_check_constraint(
        "ck_po_unit_cost_nonneg",
        "purchase_orders",
        "unit_cost IS NULL OR unit_cost >= 0",
        schema="business",
    )
    op.create_check_constraint(
        "ck_inv_on_hand_nonneg",
        "inventory_positions",
        "on_hand_qty IS NULL OR on_hand_qty >= 0",
        schema="business",
    )
    op.create_check_constraint(
        "ck_usage_tokens_nonneg",
        "usage_records",
        "input_tokens >= 0 AND output_tokens >= 0 AND estimated_cost_usd >= 0",
        schema="observability",
    )


def downgrade() -> None:
    """Reverse hardening constraints cleanly."""
    op.drop_constraint(
        "ck_usage_tokens_nonneg", "usage_records", schema="observability", type_="check"
    )
    op.drop_constraint(
        "ck_inv_on_hand_nonneg", "inventory_positions", schema="business", type_="check"
    )
    op.drop_constraint(
        "ck_po_unit_cost_nonneg", "purchase_orders", schema="business", type_="check"
    )
    op.drop_constraint("ck_po_qty_nonneg", "purchase_orders", schema="business", type_="check")
    op.drop_constraint(
        "ck_suppliers_lead_time_nonneg", "suppliers", schema="business", type_="check"
    )
    op.drop_constraint("ck_suppliers_on_time_rate", "suppliers", schema="business", type_="check")
    op.drop_index("ix_ml_model_versions_tenant_id", table_name="model_versions", schema="ml")
    op.drop_column("model_versions", "tenant_id", schema="ml")
