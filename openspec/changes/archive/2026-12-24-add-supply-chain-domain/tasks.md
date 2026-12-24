## 1. Domain & Contracts
- [x] 1.1 Add pure supply-chain normalization, deduplication, entity-resolution, missing-data, and data-quality scoring logic in `packages/domain`
- [x] 1.2 Add synthetic dataset generator (explicitly labelled `is_synthetic=True`) with repeatable seed scenarios
- [x] 1.3 Add Pydantic v2 contracts for supply-chain entities and CSV/JSON import payloads in `packages/contracts`

## 2. Database & Migration
- [x] 2.1 Add SQLAlchemy 2 models for `business` schema (`suppliers`, `supplier_sites`, `products`, `skus`, `materials`, `supplier_products`, `purchase_orders`, `inventory_positions`, `shipments`, `import_batches`, `record_versions`)
- [x] 2.2 Add reversible Alembic migration `0002_supply_chain_domain.py`
- [x] 2.3 Implement tenant-scoped supply-chain & import repositories with provenance and change-history recording

## 3. API & Verification
- [x] 3.1 Expose `/api/v1/{suppliers,products,skus,materials,purchase-orders,inventory,shipments,imports}` endpoints with RBAC and tenant isolation
- [x] 3.2 Add unit, integration (CSV/JSON import, dedup, entity resolution, quality scoring, cross-tenant isolation), and Alembic roundtrip tests
- [x] 3.3 Run Ruff, `mypy --strict`, pytest, and archive OpenSpec change
