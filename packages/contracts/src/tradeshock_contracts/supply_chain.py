"""Pydantic v2 contracts for supply-chain domain entities and imports."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from tradeshock_contracts.api import StrictModel

CriticalityLiteral = Literal["low", "medium", "high", "critical"]
SubstitutabilityLiteral = Literal["high", "medium", "low", "single_source"]


class SupplierCreateRequest(StrictModel):
    external_code: str | None = Field(default=None, max_length=64)
    name: str = Field(min_length=1, max_length=200)
    country_code: str | None = Field(default=None, max_length=8)
    criticality: CriticalityLiteral = "medium"
    substitutability: SubstitutabilityLiteral = "medium"
    on_time_rate: Decimal | None = Field(default=None, ge=Decimal("0"), le=Decimal("1"))
    avg_lead_time_days: int | None = Field(default=None, ge=0, le=365)
    site_name: str | None = Field(default=None, max_length=120)
    region: str | None = Field(default=None, max_length=120)
    port_code: str | None = Field(default=None, max_length=16)
    source_type: str = Field(default="manual", max_length=32)
    source_record_id: str | None = Field(default=None, max_length=128)
    is_synthetic: bool = False


class SupplierResponse(StrictModel):
    id: UUID
    tenant_id: UUID
    external_code: str | None
    name: str
    normalized_name: str
    country_code: str | None
    criticality: str
    substitutability: str
    on_time_rate: Decimal | None
    avg_lead_time_days: int | None
    data_quality_score: Decimal
    missing_fields: list[str]
    source_type: str
    is_synthetic: bool
    duplicate_of_supplier_id: UUID | None
    match_confidence: Decimal | None
    version: int
    created_at: datetime


class SupplierSiteResponse(StrictModel):
    id: UUID
    tenant_id: UUID
    supplier_id: UUID
    site_name: str
    country_code: str | None
    region: str | None
    port_code: str | None
    is_synthetic: bool


class ProductCreateRequest(StrictModel):
    name: str = Field(min_length=1, max_length=200)
    category: str | None = Field(default=None, max_length=120)
    sku_code: str = Field(min_length=1, max_length=64)
    unit: str | None = Field(default=None, max_length=32)
    unit_cost: Decimal | None = Field(default=None, ge=Decimal("0"))
    currency: str | None = Field(default=None, max_length=8)
    selling_price: Decimal | None = Field(default=None, ge=Decimal("0"))
    supplier_id: UUID | None = None
    material_name: str | None = Field(default=None, max_length=120)
    is_synthetic: bool = False


class SkuResponse(StrictModel):
    id: UUID
    tenant_id: UUID
    product_id: UUID
    product_name: str
    category: str | None
    sku_code: str
    unit: str | None
    unit_cost: Decimal | None
    currency: str | None
    selling_price: Decimal | None
    data_quality_score: Decimal
    missing_fields: list[str]
    is_synthetic: bool


class PurchaseOrderLineInput(StrictModel):
    line_number: int | None = Field(default=None, ge=1)
    sku_id: UUID
    quantity: Decimal | None = Field(default=None, gt=Decimal("0"))
    unit_cost: Decimal | None = Field(default=None, ge=Decimal("0"))
    currency: str | None = Field(default=None, max_length=8)
    expected_delivery_date: date | None = None


class PurchaseOrderCreateRequest(StrictModel):
    po_number: str = Field(min_length=1, max_length=64)
    supplier_id: UUID
    sku_id: UUID | None = None
    quantity: Decimal | None = Field(default=None, gt=Decimal("0"))
    unit_cost: Decimal | None = Field(default=None, ge=Decimal("0"))
    currency: str | None = Field(default=None, max_length=8)
    expected_delivery_date: date | None = None
    lines: list[PurchaseOrderLineInput] | None = Field(default=None, min_length=1, max_length=200)
    status: Literal["open", "in_transit", "delayed", "received", "cancelled"] = "open"
    is_synthetic: bool = False

    @model_validator(mode="after")
    def validate_lines_or_legacy(self) -> PurchaseOrderCreateRequest:
        if self.lines is not None:
            if self.sku_id is not None or self.quantity is not None or self.unit_cost is not None:
                raise ValueError(
                    "Provide either legacy single-line fields (sku_id/quantity/unit_cost) "
                    "or lines, not both."
                )
            if self.currency is not None or self.expected_delivery_date is not None:
                raise ValueError(
                    "Provide currency/expected_delivery_date per line when using lines."
                )
            line_numbers = [ln.line_number for ln in self.lines if ln.line_number is not None]
            if line_numbers:
                if len(line_numbers) != len(self.lines):
                    raise ValueError("If any line_number is provided, all lines need one.")
                if len(set(line_numbers)) != len(line_numbers):
                    raise ValueError("Line numbers must be unique within a purchase order.")
        elif self.sku_id is None:
            raise ValueError("Either sku_id or lines must be provided.")
        return self


class PurchaseOrderLineResponse(StrictModel):
    id: UUID
    tenant_id: UUID
    purchase_order_id: UUID
    line_number: int
    sku_id: UUID
    quantity: Decimal | None
    unit_cost: Decimal | None
    currency: str | None
    total_value: Decimal | None
    expected_delivery_date: date | None
    missing_fields: list[str]
    is_synthetic: bool


class PurchaseOrderResponse(StrictModel):
    id: UUID
    tenant_id: UUID
    po_number: str
    supplier_id: UUID
    sku_id: UUID
    quantity: Decimal | None
    unit_cost: Decimal | None
    currency: str | None
    total_value: Decimal | None
    expected_delivery_date: date | None
    status: str
    missing_fields: list[str]
    is_synthetic: bool
    lines: list[PurchaseOrderLineResponse] = Field(default_factory=list)


class InventoryUpsertRequest(StrictModel):
    sku_id: UUID
    location: str = Field(default="MAIN-DC", min_length=1, max_length=64)
    on_hand_qty: Decimal | None = Field(default=None, ge=Decimal("0"))
    reserved_qty: Decimal | None = Field(default=None, ge=Decimal("0"))
    avg_daily_demand: Decimal | None = Field(default=None, ge=Decimal("0"))
    safety_stock_days: int | None = Field(default=None, ge=0, le=365)
    reorder_point: Decimal | None = Field(default=None, ge=Decimal("0"))
    is_synthetic: bool = False


class InventoryResponse(StrictModel):
    id: UUID
    tenant_id: UUID
    sku_id: UUID
    location: str
    on_hand_qty: Decimal | None
    reserved_qty: Decimal | None
    available_qty: Decimal | None
    avg_daily_demand: Decimal | None
    safety_stock_days: int | None
    reorder_point: Decimal | None
    missing_fields: list[str]
    is_synthetic: bool


class ShipmentCreateRequest(StrictModel):
    shipment_ref: str = Field(min_length=1, max_length=64)
    purchase_order_id: UUID
    carrier: str | None = Field(default=None, max_length=120)
    origin_port: str | None = Field(default=None, max_length=16)
    dest_port: str | None = Field(default=None, max_length=16)
    eta_date: date | None = None
    actual_delivery_date: date | None = None
    status: Literal["planned", "in_transit", "delayed", "customs_hold", "delivered"] = "in_transit"
    is_synthetic: bool = False


class ShipmentResponse(StrictModel):
    id: UUID
    tenant_id: UUID
    shipment_ref: str
    purchase_order_id: UUID
    carrier: str | None
    origin_port: str | None
    dest_port: str | None
    eta_date: date | None
    actual_delivery_date: date | None
    status: str
    is_synthetic: bool


class SupplierImportRequest(StrictModel):
    format: Literal["json", "csv"]
    payload: str = Field(min_length=1, max_length=2_000_000)
    source_name: str = Field(default="upload", max_length=120)
    is_synthetic: bool = False


class ImportRowError(StrictModel):
    row_number: int
    field: str
    message: str


class ImportBatchResponse(StrictModel):
    id: UUID
    tenant_id: UUID
    entity_type: str
    source_format: str
    source_name: str
    content_hash: str
    total_rows: int
    accepted_rows: int
    duplicate_rows: int
    error_rows: int
    errors: list[ImportRowError]
    data_quality_score: Decimal
    is_synthetic: bool
    created_at: datetime


class SeedDemoResponse(StrictModel):
    scenario_name: str
    is_synthetic: bool
    assumptions: list[str]
    suppliers_created: int
    skus_created: int
    purchase_orders_created: int
    inventory_created: int
    shipments_created: int
