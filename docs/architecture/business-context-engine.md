# Business Context Engine & Exposure Explanation

Tables (migration `0006`, schema `business`): `customers`,
`customer_commitments`, `supplier_contracts`, `warehouses`, alongside the v0.1
supplier/site/product/material/SKU/PO/inventory/shipment graph.

## APIs (`routes_context.py`)
- CRUD-lite: customers (idempotent by normalized name), customer commitments
  (validates customer + SKU ownership), supplier contracts (unique `contract_ref`
  per tenant), warehouses (idempotent by code). Writes require analyst+; seed requires admin.
- `POST /imports/seed-intelligence-demo` (admin): deterministic synthetic
  customers/commitments/contracts/warehouses + 3 synthetic documents.

## Exposure
- `GET /exposure/overview`: per-supplier open PO count/value, active/delayed
  shipments, lowest inventory coverage days, risk flags
  (`critical_supplier`, `single_source`, `delayed_shipments`,
  `low_inventory_coverage`, `low_on_time_rate`).
- `GET /exposure/events/{id}/explain`: deterministic supplier matches with
  confidence/reasons plus active contract refs, affected SKUs, open customer
  commitment counts/quantities, totals, and explicit gap records. Formula
  version `exposure_explain_v1` is stored in every response for lineage.
- The v0.1 `/exposure/events/{id}` contract is unchanged.

Money/quantities are `Decimal` end-to-end (Numeric columns); missing values
surface as gaps/`null`, never fabricated zeroes.
