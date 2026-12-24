"""Phase 1 supply-chain `business` schema migration (reversible).

Revision ID: 0002_supply_chain_domain
Revises: 0001_phase0_foundation
Create Date: 2026-12-24
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_supply_chain_domain"
down_revision: str | Sequence[str] | None = "0001_phase0_foundation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_JSONB = postgresql.JSONB(astext_type=sa.Text())


def upgrade() -> None:
    """Create business schema and Phase 1 supply-chain tables."""
    op.execute("CREATE SCHEMA IF NOT EXISTS business")

    op.create_table(
        "import_batches",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("identity.tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("entity_type", sa.String(64), nullable=False),
        sa.Column("source_format", sa.String(16), nullable=False),
        sa.Column("source_name", sa.String(120), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("total_rows", sa.Integer(), nullable=False),
        sa.Column("accepted_rows", sa.Integer(), nullable=False),
        sa.Column("duplicate_rows", sa.Integer(), nullable=False),
        sa.Column("error_rows", sa.Integer(), nullable=False),
        sa.Column("errors", _JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("data_quality_score", sa.Numeric(5, 2), nullable=False),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        schema="business",
    )

    op.create_table(
        "suppliers",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("identity.tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("external_code", sa.String(64), nullable=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("normalized_name", sa.String(200), nullable=False),
        sa.Column("country_code", sa.String(2), nullable=True),
        sa.Column("criticality", sa.String(16), nullable=False, server_default="medium"),
        sa.Column("substitutability", sa.String(24), nullable=False, server_default="medium"),
        sa.Column("on_time_rate", sa.Numeric(5, 4), nullable=True),
        sa.Column("avg_lead_time_days", sa.Integer(), nullable=True),
        sa.Column("data_quality_score", sa.Numeric(5, 2), nullable=False),
        sa.Column("missing_fields", _JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("source_type", sa.String(32), nullable=False, server_default="manual"),
        sa.Column("source_record_id", sa.String(128), nullable=True),
        sa.Column(
            "import_batch_id",
            sa.Uuid(),
            sa.ForeignKey("business.import_batches.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "duplicate_of_supplier_id",
            sa.Uuid(),
            sa.ForeignKey("business.suppliers.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("match_confidence", sa.Numeric(5, 2), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "criticality IN ('low', 'medium', 'high', 'critical')", name="ck_suppliers_criticality"
        ),
        sa.CheckConstraint(
            "substitutability IN ('high', 'medium', 'low', 'single_source')",
            name="ck_suppliers_substitutability",
        ),
        schema="business",
    )
    op.create_index(
        "ix_suppliers_tenant_norm_name",
        "suppliers",
        ["tenant_id", "normalized_name"],
        schema="business",
    )

    op.create_table(
        "supplier_sites",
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
        sa.Column("site_name", sa.String(120), nullable=False),
        sa.Column("country_code", sa.String(2), nullable=True),
        sa.Column("region", sa.String(120), nullable=True),
        sa.Column("port_code", sa.String(16), nullable=True),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        schema="business",
    )

    op.create_table(
        "products",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("identity.tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("category", sa.String(120), nullable=True),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        schema="business",
    )

    op.create_table(
        "materials",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("identity.tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("category", sa.String(120), nullable=True),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("tenant_id", "name", name="uq_materials_tenant_name"),
        schema="business",
    )

    op.create_table(
        "skus",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("identity.tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "product_id",
            sa.Uuid(),
            sa.ForeignKey("business.products.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "material_id",
            sa.Uuid(),
            sa.ForeignKey("business.materials.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("sku_code", sa.String(64), nullable=False),
        sa.Column("unit", sa.String(32), nullable=True),
        sa.Column("unit_cost", sa.Numeric(14, 4), nullable=True),
        sa.Column("currency", sa.String(3), nullable=True),
        sa.Column("selling_price", sa.Numeric(14, 4), nullable=True),
        sa.Column("data_quality_score", sa.Numeric(5, 2), nullable=False),
        sa.Column("missing_fields", _JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("tenant_id", "sku_code", name="uq_skus_tenant_code"),
        schema="business",
    )

    op.create_table(
        "supplier_products",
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
        sa.Column(
            "sku_id",
            sa.Uuid(),
            sa.ForeignKey("business.skus.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("is_primary", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.UniqueConstraint("tenant_id", "supplier_id", "sku_id", name="uq_supplier_sku"),
        schema="business",
    )

    op.create_table(
        "purchase_orders",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("identity.tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("po_number", sa.String(64), nullable=False),
        sa.Column(
            "supplier_id",
            sa.Uuid(),
            sa.ForeignKey("business.suppliers.id", ondelete="CASCADE"),
            nullable=False,
        ),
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
        sa.Column("status", sa.String(24), nullable=False, server_default="open"),
        sa.Column("missing_fields", _JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("tenant_id", "po_number", name="uq_po_tenant_number"),
        sa.CheckConstraint(
            "status IN ('open', 'in_transit', 'delayed', 'received', 'cancelled')",
            name="ck_po_status",
        ),
        schema="business",
    )

    op.create_table(
        "inventory_positions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("identity.tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "sku_id",
            sa.Uuid(),
            sa.ForeignKey("business.skus.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("location", sa.String(64), nullable=False, server_default="MAIN-DC"),
        sa.Column("on_hand_qty", sa.Numeric(14, 2), nullable=True),
        sa.Column("reserved_qty", sa.Numeric(14, 2), nullable=True),
        sa.Column("avg_daily_demand", sa.Numeric(14, 4), nullable=True),
        sa.Column("safety_stock_days", sa.Integer(), nullable=True),
        sa.Column("missing_fields", _JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("tenant_id", "sku_id", "location", name="uq_inv_tenant_sku_loc"),
        schema="business",
    )

    op.create_table(
        "shipments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("identity.tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("shipment_ref", sa.String(64), nullable=False),
        sa.Column(
            "purchase_order_id",
            sa.Uuid(),
            sa.ForeignKey("business.purchase_orders.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("carrier", sa.String(120), nullable=True),
        sa.Column("origin_port", sa.String(16), nullable=True),
        sa.Column("dest_port", sa.String(16), nullable=True),
        sa.Column("eta_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(24), nullable=False, server_default="in_transit"),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("tenant_id", "shipment_ref", name="uq_shipment_tenant_ref"),
        sa.CheckConstraint(
            "status IN ('planned', 'in_transit', 'delayed', 'customs_hold', 'delivered')",
            name="ck_shipment_status",
        ),
        schema="business",
    )

    op.create_table(
        "record_versions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "tenant_id",
            sa.Uuid(),
            sa.ForeignKey("identity.tenants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("entity_type", sa.String(64), nullable=False),
        sa.Column("entity_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("snapshot", _JSONB, nullable=False),
        sa.Column("reason", sa.Text(), nullable=False, server_default="created"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        schema="business",
    )
    op.create_index(
        "ix_record_versions_lookup",
        "record_versions",
        ["tenant_id", "entity_type", "entity_id"],
        schema="business",
    )


def downgrade() -> None:
    """Drop Phase 1 business tables and schema cleanly."""
    for table in (
        "record_versions",
        "shipments",
        "inventory_positions",
        "purchase_orders",
        "supplier_products",
        "skus",
        "materials",
        "products",
        "supplier_sites",
        "suppliers",
        "import_batches",
    ):
        op.drop_table(table, schema="business")
    op.execute("DROP SCHEMA IF EXISTS business")
