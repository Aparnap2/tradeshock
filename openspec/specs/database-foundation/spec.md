# database-foundation Specification

## Purpose
TBD - created by archiving change add-foundation-scaffold. Update Purpose after archive.
## Requirements
### Requirement: SQLAlchemy 2 and Reversible Alembic Migrations
The persistence layer (`packages/database`) SHALL use SQLAlchemy 2 and Alembic targeting PostgreSQL with `pgvector` support, organizing Phase 0 tables into `identity`, `audit`, and `observability` schemas with UUID primary keys and reversible migrations.

#### Scenario: Migrations run cleanly from an empty database
- **WHEN** `alembic upgrade head` is executed against an empty PostgreSQL database with `pgvector` available
- **THEN** the `pgvector` extension and the `identity`, `audit`, and `observability` tables are created with all constraints and indexes

#### Scenario: Migrations roll back cleanly
- **WHEN** `alembic downgrade base` is executed after upgrading to head
- **THEN** the Phase 0 tables and schemas created by the migration are removed without errors

### Requirement: Tenant-Scoped Repository Boundaries
All tenant-owned tables SHALL include a non-null `tenant_id` foreign key, and repository/query helpers MUST require an explicit tenant context so queries cannot accidentally omit tenant filtering.

#### Scenario: Tenant-scoped query never returns another tenant's rows
- **WHEN** records exist for Tenant A and Tenant B and a repository query runs with Tenant A's context
- **THEN** only Tenant A's records are returned

### Requirement: Idempotency Key Persistence
The `observability.idempotency_keys` table SHALL enforce uniqueness on `(tenant_id, scope, key)` and store request fingerprint, processing state, and expiration to prevent duplicate processing of state-changing operations.

#### Scenario: Duplicate idempotency key is rejected or replayed safely
- **WHEN** two requests with the same `(tenant_id, scope, key)` are submitted
- **THEN** the database enforces the uniqueness constraint so duplicate side effects cannot execute; a matching payload returns the recorded outcome, and a mismatched payload is rejected with a conflict error (`409`)

### Requirement: Usage and Cost Accounting Primitive
The `observability.usage_records` table SHALL persist provider, model identifier, input/output token counts, estimated cost in minor units or decimal precision, latency, correlation ID, and tenant ID to support cost observability in later phases.

#### Scenario: Model usage record stores precise non-float cost metadata
- **WHEN** an LLM provider call completes
- **THEN** a usage record can be persisted with exact decimal/integer monetary precision and correlation metadata linked to the tenant

