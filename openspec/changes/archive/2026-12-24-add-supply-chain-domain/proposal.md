## Why
Phase 0 established the platform foundation (`identity`, `audit`, `observability`, auth, LangGraph skeleton, and web shell). TradeShock now needs its core supply-chain domain model and data-import pipeline so tenants can load, validate, deduplicate, score, version, and inspect supplier, product, SKU, material, purchase-order, inventory, and shipment records with full provenance.

## What Changes
- Add PostgreSQL `business` schema via reversible Alembic migration `0002_supply_chain_domain`:
  - `suppliers`, `supplier_sites`, `products`, `skus`, `materials`, `supplier_products`, `purchase_orders`, `inventory_positions`, `shipments`, `import_batches`, `record_versions`
- Track tenant ownership (`tenant_id`), provenance (`source_type`, `source_record_id`, `import_batch_id`, `retrieved_at`, `content_hash`, `is_synthetic`), data-quality score, explicit missing-data flags, and version history.
- Implement pure domain logic in `packages/domain/src/tradeshock_domain/supply_chain.py`: currency/unit normalization, missing-data policy helpers, exact/normalized supplier deduplication & entity resolution, and deterministic data-quality scoring.
- Implement CSV and JSON ingestion/validation service in `packages/database/src/tradeshock_database/supply_chain.py` with idempotent batch tracking and error reporting.
- Add clearly labelled **synthetic dataset generator** (`packages/domain/src/tradeshock_domain/synthetic.py`) and repeatable seed scenario (critical overseas supplier disruption scenario).
- Expose versioned FastAPI endpoints under `/api/v1/{suppliers,supplier-sites,products,skus,materials,purchase-orders,inventory,shipments,imports}/*` with RBAC, tenant isolation, and audit events.

## Impact
- Affected specs: new capability `supply-chain-domain`
- Affected code: `packages/domain`, `packages/contracts`, `packages/database`, `apps/api`, `tests/`
- Reversible migration: `0002_supply_chain_domain.py`
