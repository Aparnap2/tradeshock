# supply-chain-domain Specification

## Purpose
TBD - created by archiving change add-supply-chain-domain. Update Purpose after archive.
## Requirements
### Requirement: Canonical Tenant-Scoped Supply-Chain Data Model
The system SHALL persist tenant-scoped `suppliers`, `supplier_sites`, `products`, `skus`, `materials`, `supplier_products`, `purchase_orders`, `inventory_positions`, `shipments`, `import_batches`, and `record_versions` under the `business` schema with UUID keys, explicit `tenant_id`, lead times, delivery performance, criticality, substitutability, currency-safe `Numeric` amounts, and full provenance metadata.

#### Scenario: Missing business values are represented explicitly
- **WHEN** an imported record omits unit cost, currency, delivery date, or inventory quantity
- **THEN** the system stores `NULL` with explicit missing-data warning flags rather than substituting `0`, `USD`, or estimated dates

### Requirement: CSV and JSON Import with Deduplication and Quality Scoring
The system SHALL accept CSV and JSON supply-chain imports, validate each record, preserve original source references and content hashes, detect duplicate suppliers across exact/normalized names and external codes, compute a deterministic data-quality score (`0.0`–`1.0`), record validation errors per row without corrupting valid rows, and maintain record version history.

#### Scenario: Duplicate supplier is flagged during import
- **WHEN** a batch imports `"Apex Electronics Co., Ltd."` alongside an existing `"Apex Electronics"` in the same country or matching external code
- **THEN** the system links or flags the record as a potential duplicate with entity-resolution confidence and stores the validation finding

#### Scenario: Cross-tenant supply-chain records remain strictly isolated
- **WHEN** Tenant A queries suppliers, purchase orders, or inventory
- **THEN** zero records belonging to Tenant B are returned

### Requirement: Labelled Synthetic Dataset Generator
The system SHALL provide a deterministic synthetic supply-chain dataset generator whose emitted records are explicitly labelled `is_synthetic=True` and `source_type="synthetic"` so tests and demos never masquerade as live customer data.

#### Scenario: Synthetic seed data is repeatable and clearly labelled
- **WHEN** the synthetic generator runs with a fixed seed
- **THEN** it produces identical coherent supplier, site, product, SKU, material, PO, inventory, and shipment records all marked `is_synthetic=True`

