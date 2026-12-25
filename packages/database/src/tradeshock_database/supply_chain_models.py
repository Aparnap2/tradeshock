"""SQLAlchemy 2 ORM models for the Phase 1 `business` supply-chain schema."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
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


class ImportBatchModel(Base):
    """Provenance and quality summary for a CSV/JSON import batch."""

    __tablename__ = "import_batches"
    __table_args__ = (
        Index("ix_import_batches_tenant_created", "tenant_id", "created_at"),
        {"schema": "business"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity.tenants.id", ondelete="CASCADE"), nullable=False
    )
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source_format: Mapped[str] = mapped_column(String(16), nullable=False)
    source_name: Mapped[str] = mapped_column(String(120), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    total_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    accepted_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    duplicate_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    error_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    errors_json: Mapped[list[dict[str, Any]]] = mapped_column(
        "errors", JsonPayload, nullable=False, default=list
    )
    data_quality_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class SupplierModel(Base):
    """Canonical tenant-scoped supplier record with provenance and dedup status."""

    __tablename__ = "suppliers"
    __table_args__ = (
        Index("ix_suppliers_tenant_norm_name", "tenant_id", "normalized_name"),
        CheckConstraint(
            "criticality IN ('low', 'medium', 'high', 'critical')",
            name="ck_suppliers_criticality",
        ),
        CheckConstraint(
            "substitutability IN ('high', 'medium', 'low', 'single_source')",
            name="ck_suppliers_substitutability",
        ),
        {"schema": "business"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity.tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    external_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(200), nullable=False)
    country_code: Mapped[str | None] = mapped_column(String(2), nullable=True)
    criticality: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    substitutability: Mapped[str] = mapped_column(String(24), nullable=False, default="medium")
    on_time_rate: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    avg_lead_time_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    data_quality_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    missing_fields: Mapped[list[str]] = mapped_column(JsonPayload, nullable=False, default=list)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False, default="manual")
    source_record_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    import_batch_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("business.import_batches.id", ondelete="SET NULL"), nullable=True
    )
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    duplicate_of_supplier_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("business.suppliers.id", ondelete="SET NULL"), nullable=True
    )
    match_confidence: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class SupplierSiteModel(Base):
    """Physical manufacturing or shipping site operated by a supplier."""

    __tablename__ = "supplier_sites"
    __table_args__ = (
        Index("ix_supplier_sites_tenant_country", "tenant_id", "country_code"),
        {"schema": "business"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity.tenants.id", ondelete="CASCADE"), nullable=False
    )
    supplier_id: Mapped[UUID] = mapped_column(
        ForeignKey("business.suppliers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    site_name: Mapped[str] = mapped_column(String(120), nullable=False)
    country_code: Mapped[str | None] = mapped_column(String(2), nullable=True)
    region: Mapped[str | None] = mapped_column(String(120), nullable=True)
    port_code: Mapped[str | None] = mapped_column(String(16), nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ProductModel(Base):
    """Tenant product catalog entry."""

    __tablename__ = "products"
    __table_args__ = ({"schema": "business"},)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity.tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str | None] = mapped_column(String(120), nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class MaterialModel(Base):
    """Key component or raw material referenced by SKUs."""

    __tablename__ = "materials"
    __table_args__ = (
        UniqueConstraint("tenant_id", "name", name="uq_materials_tenant_name"),
        {"schema": "business"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity.tenants.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str | None] = mapped_column(String(120), nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class SkuModel(Base):
    """Stock-keeping unit with currency-safe pricing and explicit missingness."""

    __tablename__ = "skus"
    __table_args__ = (
        UniqueConstraint("tenant_id", "sku_code", name="uq_skus_tenant_code"),
        {"schema": "business"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity.tenants.id", ondelete="CASCADE"), nullable=False
    )
    product_id: Mapped[UUID] = mapped_column(
        ForeignKey("business.products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    material_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("business.materials.id", ondelete="SET NULL"), nullable=True
    )
    sku_code: Mapped[str] = mapped_column(String(64), nullable=False)
    unit: Mapped[str | None] = mapped_column(String(32), nullable=True)
    unit_cost: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    selling_price: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    data_quality_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    missing_fields: Mapped[list[str]] = mapped_column(JsonPayload, nullable=False, default=list)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class SupplierProductModel(Base):
    """Many-to-many link connecting suppliers to SKUs they supply."""

    __tablename__ = "supplier_products"
    __table_args__ = (
        UniqueConstraint("tenant_id", "supplier_id", "sku_id", name="uq_supplier_sku"),
        {"schema": "business"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity.tenants.id", ondelete="CASCADE"), nullable=False
    )
    supplier_id: Mapped[UUID] = mapped_column(
        ForeignKey("business.suppliers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sku_id: Mapped[UUID] = mapped_column(
        ForeignKey("business.skus.id", ondelete="CASCADE"), nullable=False, index=True
    )
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class PurchaseOrderModel(Base):
    """Outstanding or historical purchase order."""

    __tablename__ = "purchase_orders"
    __table_args__ = (
        UniqueConstraint("tenant_id", "po_number", name="uq_po_tenant_number"),
        CheckConstraint(
            "status IN ('open', 'in_transit', 'delayed', 'received', 'cancelled')",
            name="ck_po_status",
        ),
        {"schema": "business"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity.tenants.id", ondelete="CASCADE"), nullable=False
    )
    po_number: Mapped[str] = mapped_column(String(64), nullable=False)
    supplier_id: Mapped[UUID] = mapped_column(
        ForeignKey("business.suppliers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sku_id: Mapped[UUID] = mapped_column(
        ForeignKey("business.skus.id", ondelete="CASCADE"), nullable=False, index=True
    )
    quantity: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    unit_cost: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    total_value: Mapped[Decimal | None] = mapped_column(Numeric(16, 4), nullable=True)
    expected_delivery_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="open")
    missing_fields: Mapped[list[str]] = mapped_column(JsonPayload, nullable=False, default=list)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class PurchaseOrderLineModel(Base):
    """Canonical purchase-order line item (authoritative over legacy PO columns)."""

    __tablename__ = "purchase_order_lines"
    __table_args__ = (
        UniqueConstraint("purchase_order_id", "line_number", name="uq_po_lines_po_number"),
        CheckConstraint("quantity IS NULL OR quantity > 0", name="ck_po_lines_quantity"),
        CheckConstraint("unit_cost IS NULL OR unit_cost >= 0", name="ck_po_lines_unit_cost"),
        Index("ix_po_lines_tenant_po", "tenant_id", "purchase_order_id"),
        Index("ix_po_lines_tenant_sku", "tenant_id", "sku_id"),
        {"schema": "business"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity.tenants.id", ondelete="CASCADE"), nullable=False
    )
    purchase_order_id: Mapped[UUID] = mapped_column(
        ForeignKey("business.purchase_orders.id", ondelete="CASCADE"), nullable=False
    )
    line_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    sku_id: Mapped[UUID] = mapped_column(
        ForeignKey("business.skus.id", ondelete="CASCADE"), nullable=False, index=True
    )
    quantity: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    unit_cost: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    total_value: Mapped[Decimal | None] = mapped_column(Numeric(16, 4), nullable=True)
    expected_delivery_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    missing_fields: Mapped[list[str]] = mapped_column(JsonPayload, nullable=False, default=list)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class InventoryPositionModel(Base):
    """Inventory position per tenant/SKU/location with explicit demand & safety stock."""

    __tablename__ = "inventory_positions"
    __table_args__ = (
        UniqueConstraint("tenant_id", "sku_id", "location", name="uq_inv_tenant_sku_loc"),
        CheckConstraint(
            "reorder_point IS NULL OR reorder_point >= 0",
            name="ck_inventory_positions_reorder_point",
        ),
        {"schema": "business"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity.tenants.id", ondelete="CASCADE"), nullable=False
    )
    sku_id: Mapped[UUID] = mapped_column(
        ForeignKey("business.skus.id", ondelete="CASCADE"), nullable=False, index=True
    )
    location: Mapped[str] = mapped_column(String(64), nullable=False, default="MAIN-DC")
    on_hand_qty: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    reserved_qty: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    avg_daily_demand: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    safety_stock_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reorder_point: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    missing_fields: Mapped[list[str]] = mapped_column(JsonPayload, nullable=False, default=list)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ShipmentModel(Base):
    """Shipment fulfilling a purchase order."""

    __tablename__ = "shipments"
    __table_args__ = (
        UniqueConstraint("tenant_id", "shipment_ref", name="uq_shipment_tenant_ref"),
        CheckConstraint(
            "status IN ('planned', 'in_transit', 'delayed', 'customs_hold', 'delivered')",
            name="ck_shipment_status",
        ),
        {"schema": "business"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity.tenants.id", ondelete="CASCADE"), nullable=False
    )
    shipment_ref: Mapped[str] = mapped_column(String(64), nullable=False)
    purchase_order_id: Mapped[UUID] = mapped_column(
        ForeignKey("business.purchase_orders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    carrier: Mapped[str | None] = mapped_column(String(120), nullable=True)
    origin_port: Mapped[str | None] = mapped_column(String(16), nullable=True)
    dest_port: Mapped[str | None] = mapped_column(String(16), nullable=True)
    eta_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    actual_delivery_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="in_transit")
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class RecordVersionModel(Base):
    """Immutable change-history snapshot for mutable supply-chain records."""

    __tablename__ = "record_versions"
    __table_args__ = (
        Index("ix_record_versions_lookup", "tenant_id", "entity_type", "entity_id"),
        {"schema": "business"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity.tenants.id", ondelete="CASCADE"), nullable=False
    )
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[UUID] = mapped_column(nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot: Mapped[dict[str, Any]] = mapped_column(JsonPayload, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="created")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class CustomerModel(Base):
    """Tenant customer account used for downstream commitment exposure."""

    __tablename__ = "customers"
    __table_args__ = (
        UniqueConstraint("tenant_id", "normalized_name", name="uq_customers_tenant_norm_name"),
        {"schema": "business"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity.tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(200), nullable=False)
    country_code: Mapped[str | None] = mapped_column(String(2), nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class CustomerCommitmentModel(Base):
    """Contracted future customer delivery obligation for a SKU."""

    __tablename__ = "customer_commitments"
    __table_args__ = (
        Index("ix_customer_commitments_tenant_sku", "tenant_id", "sku_id"),
        CheckConstraint(
            "status IN ('open', 'fulfilled', 'cancelled')",
            name="ck_customer_commitments_status",
        ),
        CheckConstraint("quantity IS NULL OR quantity > 0", name="ck_customer_commitments_qty"),
        {"schema": "business"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity.tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[UUID] = mapped_column(
        ForeignKey("business.customers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sku_id: Mapped[UUID] = mapped_column(
        ForeignKey("business.skus.id", ondelete="CASCADE"), nullable=False, index=True
    )
    quantity: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    contracted_price: Mapped[Decimal | None] = mapped_column(Numeric(14, 4), nullable=True)
    currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="open")
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class SupplierContractModel(Base):
    """Commercial supplier agreement metadata for context and coverage checks."""

    __tablename__ = "supplier_contracts"
    __table_args__ = (
        UniqueConstraint("tenant_id", "contract_ref", name="uq_supplier_contracts_ref"),
        CheckConstraint(
            "status IN ('active', 'expired', 'pending')", name="ck_supplier_contracts_status"
        ),
        {"schema": "business"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity.tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    supplier_id: Mapped[UUID] = mapped_column(
        ForeignKey("business.suppliers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    contract_ref: Mapped[str] = mapped_column(String(80), nullable=False)
    annual_value: Mapped[Decimal | None] = mapped_column(Numeric(16, 4), nullable=True)
    currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    lead_time_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    incoterm: Mapped[str | None] = mapped_column(String(16), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active")
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class WarehouseModel(Base):
    """Tenant warehouse / distribution centre reference."""

    __tablename__ = "warehouses"
    __table_args__ = (
        UniqueConstraint("tenant_id", "code", name="uq_warehouses_tenant_code"),
        {"schema": "business"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("identity.tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    country_code: Mapped[str | None] = mapped_column(String(2), nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
