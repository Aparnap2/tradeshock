## ADDED Requirements
### Requirement: Tenant Row-Level Security on v0.3 Tables
The system SHALL enable fail-closed PostgreSQL row-level security policies on every new tenant-owned v0.3 table so that queries under a non-owner role without tenant context return zero rows and only scoped tenant rows are visible.

#### Scenario: RLS probe sees no rows without tenant context
- **WHEN** the non-owner probe role queries corroboration or action dispatch tables without setting `app.current_tenant_id`
- **THEN** the query returns zero rows across tenants

#### Scenario: RLS probe sees only its tenant rows
- **WHEN** the probe role sets `app.current_tenant_id` to tenant A
- **THEN** only tenant A rows are visible and tenant B rows remain hidden

### Requirement: Operational Hardening Evidence
The system SHALL provide verification evidence for concurrent worker-safe processing, dependency vulnerability scanning, and a backup/restore drill executed against a scratch database without modifying the primary database.

#### Scenario: Backup restore drill verifies restored database
- **WHEN** the restore drill runs against a scratch database
- **THEN** migrations, schema tables, and representative row counts are verified in the scratch database and the primary database is untouched

#### Scenario: Concurrent action execution produces one side effect
- **WHEN** multiple workers or requests execute the same approved action concurrently
- **THEN** the unique idempotency constraint yields one dispatch record and one receiver delivery with consistent verified state
