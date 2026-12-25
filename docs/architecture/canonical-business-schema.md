# Canonical Business Context Schema (MVP Freeze v1)

Status: **Frozen for Supplier Disruption Response MVP** (2026-12-25).
Owner: TradeShock engineering. Changes require an OpenSpec proposal.

The MVP answers one question: *what does a supplier disruption affect, and what
should we do before stockout?* This document freezes the business-context
entities needed for that workflow, audits the existing `business` schema, and
specifies the additive migration (`0008_supplier_disruption_mvp`) that closes
the gaps without breaking existing v0.1–v0.3 endpoints.

## Freeze principles

1. All records are tenant-scoped (`tenant_id`) and protected by fail-closed
   PostgreSQL RLS for non-owner roles.
2. Missing business values stay `NULL` and are listed in `missing_fields`;
   they are never silently defaulted to zero, today, USD, or a guessed value.
3. Money and quantities use `Decimal` / `Numeric`, never float.
4. Synthetic fixtures carry `is_synthetic = true` and are never represented as
   real customer data.
5. Purchase-order line items are authoritative; legacy single-line PO columns
   remain readable for backward compatibility.
6. Existing migrations are immutable; forward-only additive changes land in
   `0008_supplier_disruption_mvp` with a reversible `downgrade()`.

## Canonical entities

### Supplier and site

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| `suppliers.id` | UUID | yes | PK |
| `suppliers.tenant_id` | UUID | yes | FK tenant, indexed |
| `suppliers.external_code` | text(64) | no | source-system key, normalized |
| `suppliers.name` / `normalized_name` | text(200) | yes | dedup key |
| `suppliers.country_code` | char(2) ISO | no | `UK`/`EU` invalid; `NULL` if unknown |
| `suppliers.criticality` | enum | yes | low/medium/high/critical |
| `suppliers.substitutability` | enum | yes | high/medium/low/single_source |
| `suppliers.on_time_rate` | numeric | no | 0..1; missing = unknown |
| `suppliers.avg_lead_time_days` | int | no | calendar days |
| `suppliers.missing_fields` | jsonb | yes | explicit gaps |
| `suppliers.is_synthetic` | bool | yes | fixture label |
| `supplier_sites.id`, `supplier_id` | UUID | yes | FK supplier |
| `supplier_sites.site_name` | text(120) | yes | plant/DC |
| `supplier_sites.country_code`, `region`, `port_code` | text | no | exposure match inputs |

### Product, material, SKU, supplier-product link

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| `products.id`, `tenant_id`, `name` | — | yes | catalog name |
| `products.category` | text(120) | no | free-text category |
| `materials.id`, `name` | — | yes when used | optional component/material |
| `skus.id`, `tenant_id`, `product_id` | UUID | yes | SKU belongs to product |
| `skus.material_id` | UUID | no | optional material link |
| `skus.sku_code` | text(64) | yes | unique per tenant |
| `skus.unit`, `currency` | text | no | no silent defaults |
| `skus.unit_cost`, `selling_price` | numeric(14,4) | no | Decimal currency values |
| `skus.data_quality_score` | numeric(5,2) | yes | computed |
| `skus.missing_fields`, `is_synthetic` | json/jsonb/bool | yes | explicit |
| `supplier_products.supplier_id`, `sku_id` | UUID | yes | unique per tenant pair |
| `supplier_products.is_primary` | bool | yes | source concentration input |
| `supplier_products.is_synthetic` | bool | yes | fixture label |

### Purchase order and line

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| `purchase_orders.id`, `tenant_id`, `po_number` | — | yes | unique per tenant |
| `purchase_orders.supplier_id` | UUID | yes | header supplier |
| `purchase_orders.status` | enum | yes | open/in_transit/delayed/received/cancelled |
| `purchase_orders.expected_delivery_date` | date | no | legacy/header convenience |
| `purchase_orders.missing_fields`, `is_synthetic` | — | yes | explicit |
| `purchase_order_lines.id`, `tenant_id`, `purchase_order_id` | UUID | yes | canonical line |
| `purchase_order_lines.line_number` | int | yes | unique per PO |
| `purchase_order_lines.sku_id` | UUID | yes | SKU being purchased |
| `purchase_order_lines.quantity` | numeric(14,2) | no | missing = unknown |
| `purchase_order_lines.unit_cost` | numeric(14,4) | no | missing = unknown |
| `purchase_order_lines.currency` | char(3) | no | missing = unknown |
| `purchase_order_lines.total_value` | numeric(16,4) | no | line qty × unit cost when both present |
| `purchase_order_lines.expected_delivery_date` | date | no | line-level arrival |
| `purchase_order_lines.missing_fields`, `is_synthetic` | — | yes | explicit |

Legacy `purchase_orders.supplier_id`, `sku_id`, `quantity`, `unit_cost`,
`currency`, `total_value` remain for v0.1 API compatibility and are mirrored
with line 1 for single-line writes. New code reads lines when present and
falls back to the legacy columns only when no line rows exist.

### Inventory position

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| `inventory_positions.id`, `tenant_id`, `sku_id` | UUID | yes | |
| `inventory_positions.location` | text(64) | yes | default `MAIN-DC` |
| `inventory_positions.on_hand_qty` | numeric(14,2) | no | missing = unknown |
| `inventory_positions.reserved_qty` | numeric(14,2) | no | available = on_hand − reserved |
| `inventory_positions.avg_daily_demand` | numeric(14,4) | no | missing = unknown; no zero fill |
| `inventory_positions.safety_stock_days` | int | no | buffer horizon |
| `inventory_positions.reorder_point` | numeric(14,2) | no | **NEW in 0008**; optional threshold |
| `inventory_positions.missing_fields`, `is_synthetic` | — | yes | explicit |

### Shipment

| Field | Type | Required | Notes |
| --- | --- | --- | --- |
| `shipments.id`, `tenant_id`, `shipment_ref` | — | yes | unique per tenant |
| `shipments.purchase_order_id` | UUID | yes | FK purchase order |
| `shipments.carrier`, `origin_port`, `dest_port` | text | no | |
| `shipments.eta_date` | date | no | expected arrival |
| `shipments.actual_delivery_date` | date | no | **NEW in 0008**; NULL until delivered |
| `shipments.status` | enum | yes | planned/in_transit/delayed/customs_hold/delivered |
| `shipments.is_synthetic` | bool | yes | |

### Customer commitment and contract/warehouse context

| Entity | Existing columns | Gap in 0008 |
| --- | --- | --- |
| `customers` | id, tenant_id, name, normalized_name, country_code, is_synthetic | none (RLS present) |
| `customer_commitments` | id, tenant_id, customer_id, sku_id, quantity, contracted_price, currency, due_date, status, is_synthetic | none (RLS present) |
| `supplier_contracts` | id, tenant_id, supplier_id, contract_ref, annual_value, currency, lead_time_days, incoterm, status, is_synthetic | none (RLS present) |
| `warehouses` | id, tenant_id, code, name, country_code, is_synthetic | none (RLS present) |

### Supporting tables (not workflow entities)

`import_batches` and `record_versions` remain internal provenance/audit tables.
They are tenant-owned and receive RLS in 0008.

## Audit of existing schema vs workflow

Legend: ✅ exists and sufficient · ⚠️ exists with gap · ❌ missing.

| Workflow entity | Table(s) | Status | Finding / action |
| --- | --- | --- | --- |
| Supplier | `business.suppliers` | ✅ | RLS enabled in 0005. |
| Supplier site | `business.supplier_sites` | ⚠️ | Fields complete; **RLS missing** → enable in 0008. |
| Product | `business.products` | ⚠️ | Fields complete; **RLS missing** → enable in 0008. |
| Material | `business.materials` | ⚠️ | Fields complete; **RLS missing** → enable in 0008. |
| SKU | `business.skus` | ⚠️ | Fields complete; **RLS missing** → enable in 0008. |
| Supplier-product link | `business.supplier_products` | ⚠️ | Fields complete; **RLS missing** → enable in 0008. |
| Purchase order header | `business.purchase_orders` | ⚠️ | Embeds one SKU only; no multi-line support. RLS enabled in 0005. |
| Purchase order line | `business.purchase_order_lines` | ❌ | **NEW table in 0008**; backfill line 1 from every existing PO; RLS. |
| Inventory position | `business.inventory_positions` | ⚠️ | Missing `reorder_point`; RLS enabled in 0005. Add nullable column in 0008. |
| Shipment | `business.shipments` | ⚠️ | Missing `actual_delivery_date`; **RLS missing** → add column + RLS in 0008. |
| Customer | `business.customers` | ✅ | RLS enabled in 0006. |
| Customer commitment | `business.customer_commitments` | ✅ | RLS enabled in 0006. |
| Supplier contract | `business.supplier_contracts` | ✅ | RLS enabled in 0006. |
| Warehouse | `business.warehouses` | ✅ | RLS enabled in 0006. |
| Provenance/version tables | `business.import_batches`, `business.record_versions` | ⚠️ | **RLS missing** → enable in 0008. |

### Canonical lifecycle persistence audit

Existing lifecycle storage (`events`, `investigations`, `evidence_items`,
`scenario_runs`, `recommendations`, `action_requests`, `action_dispatches`,
`ml.model_versions`, `ml.predictions`) covers the durable records needed for
the workflow but has no canonical phase field. The lifecycle task will add
`investigations.lifecycle_phase` and keep existing `status` / `stage` /
action-approval fields as execution detail.

### Stockout prediction audit

Current `ml/pipeline.py` predicts **late-delivery risk** (supplier delay), not
SKU stockout risk. The canonical stockout contract will add a separate model
target (`sku_stockout_7d/14d/30d`) with its own persisted candidate, feature
explanations, and deterministic rule fallback. The existing late-delivery
model remains for backward compatibility until explicitly retired.

## Migration `0008_supplier_disruption_mvp`

Additive and reversible:

1. Create `business.purchase_order_lines` with tenant FK, PO FK, SKU FK,
   unique `(purchase_order_id, line_number)`, quantity/unit cost/currency/total,
   expected delivery, missing fields, synthetic flag, timestamps.
2. Backfill one line per existing `business.purchase_orders` row
   (`line_number = 1`), preserving nulls and `missing_fields`.
3. Add nullable `business.inventory_positions.reorder_point` (`Numeric(14,2)`).
4. Add nullable `business.shipments.actual_delivery_date` (`Date`).
5. Enable fail-closed RLS + `tenant_isolation_<schema>_<table>` policies on:
   `business.supplier_sites`, `business.products`, `business.materials`,
   `business.skus`, `business.supplier_products`, `business.shipments`,
   `business.purchase_order_lines`, `business.import_batches`,
   `business.record_versions`.
6. `downgrade()` removes policies, drops the two columns, and drops
   `purchase_order_lines` in reverse order.

## Out of scope for the freeze

- General ledger/accounting, autonomous purchasing, CRM, and full ERP models.
- Cross-tenant or supplier-facing portals.
- Real customer data ingestion or real supplier email/SMS delivery.
