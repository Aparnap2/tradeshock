"""Supplier Disruption Response MVP: canonical PO lines and business RLS.

Revision ID: 0008_supplier_disruption_mvp
Revises: 0007_v03_real_world_engine
Create Date: 2026-12-25
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0008_supplier_disruption_mvp"
down_revision: str | Sequence[str] | None = "0007_v03_real_world_engine"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_JSONB = postgresql.JSONB(astext_type=sa.Text())

_NEW_RLS_TABLES: tuple[tuple[str, str], ...] = (
    ("business", "supplier_sites"),
    ("business", "products"),
    ("business", "materials"),
    ("business", "skus"),
    ("business", "supplier_products"),
    ("business", "shipments"),
    ("business", "purchase_order_lines"),
    ("business", "import_batches"),
    ("business", "record_versions"),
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
    """Add canonical PO lines, reorder point, actual delivery date, and RLS."""
    op.create_table(
        "purchase_order_lines",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("identity.tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "purchase_order_id",
            sa.Uuid(),
            sa.ForeignKey("business.purchase_orders.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("line_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column(
            "sku_id",
            sa.Uuid(),
            sa.ForeignKey("business.skus.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("quantity", sa.Numeric(14, 2), nullable=True),
        sa.Column("unit_cost", sa.Numeric(14, 4), nullable=True),
        sa.Column("currency", sa.String(3), nullable=True),
        sa.Column("total_value", sa.Numeric(16, 4), nullable=True),
        sa.Column("expected_delivery_date", sa.Date(), nullable=True),
        sa.Column("missing_fields", _JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint(
            "purchase_order_id", "line_number", name="uq_po_lines_po_number"
        ),
        sa.CheckConstraint(
            "quantity IS NULL OR quantity > 0", name="ck_po_lines_quantity"
        ),
        sa.CheckConstraint(
            "unit_cost IS NULL OR unit_cost >= 0", name="ck_po_lines_unit_cost"
        ),
        schema="business",
    )
    op.create_index(
        "ix_po_lines_tenant_po",
        "purchase_order_lines",
        ["tenant_id", "purchase_order_id"],
        schema="business",
    )
    op.create_index(
        "ix_po_lines_tenant_sku",
        "purchase_order_lines",
        ["tenant_id", "sku_id"],
        schema="business",
    )

    # Backfill exactly one canonical line per existing legacy single-line PO.
    op.execute(
        """
        INSERT INTO business.purchase_order_lines (
            id, tenant_id, purchase_order_id, line_number, sku_id, quantity,
            unit_cost, currency, total_value, expected_delivery_date,
            missing_fields, is_synthetic, created_at
        )
        SELECT
            gen_random_uuid(), po.tenant_id, po.id, 1, po.sku_id, po.quantity,
            po.unit_cost, po.currency, po.total_value, po.expected_delivery_date,
            po.missing_fields, po.is_synthetic, po.created_at
        FROM business.purchase_orders AS po
        """
    )

    op.add_column(
        "inventory_positions",
        sa.Column("reorder_point", sa.Numeric(14, 2), nullable=True),
        schema="business",
    )
    op.create_check_constraint(
        "ck_inventory_positions_reorder_point",
        "inventory_positions",
        "reorder_point IS NULL OR reorder_point >= 0",
        schema="business",
    )

    op.add_column(
        "shipments",
        sa.Column("actual_delivery_date", sa.Date(), nullable=True),
        schema="business",
    )

    for schema, table in _NEW_RLS_TABLES:
        _enable_rls(schema, table)


def downgrade() -> None:
    """Remove canonical MVP columns, lines table, and new RLS policies."""
    for schema, table in reversed(_NEW_RLS_TABLES):
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{schema}_{table} ON {schema}.{table}")
        op.execute(f"ALTER TABLE {schema}.{table} DISABLE ROW LEVEL SECURITY")

    op.drop_column("shipments", "actual_delivery_date", schema="business")
    op.drop_constraint(
        "ck_inventory_positions_reorder_point",
        "inventory_positions",
        schema="business",
        type_="check",
    )
    op.drop_column("inventory_positions", "reorder_point", schema="business")
    op.drop_index("ix_po_lines_tenant_sku", table_name="purchase_order_lines", schema="business")
    op.drop_index("ix_po_lines_tenant_po", table_name="purchase_order_lines", schema="business")
    op.drop_table("purchase_order_lines", schema="business")
