# Database Integrity Report (PostgreSQL 16 + `pgvector`)

## Environment
- Image: `pgvector/pgvector:pg16` (single container on `127.0.0.1:5439`, zero redundant pulls)
- Revisions verified: `0001_phase0_foundation` → `0002_supply_chain_domain` → `0003_lifecycle_schemas` → `0004_hardening_constraints` → `downgrade base` → `upgrade head`

## Verified Invariants
- **`pgvector` Extension:** Confirmed installed (`SELECT extname FROM pg_extension WHERE extname = 'vector'` returned `'vector'`).
- **Exact Numeric Precision:** Confirmed `185.10::numeric + 0.20::numeric = 185.30` (zero float drift across monetary & quantity columns).
- **PostgreSQL `CHECK` Constraints (`0004_hardening_constraints`):**
  - `ck_suppliers_on_time_rate` (`0..1`)
  - `ck_suppliers_lead_time_nonneg` (`>= 0`)
  - `ck_po_qty_nonneg` (`> 0`)
  - `ck_po_unit_cost_nonneg` (`>= 0`)
  - `ck_inv_on_hand_nonneg` (`>= 0`) — **adversarially tested with `-5`, rejected by PostgreSQL with `IntegrityError`**
  - `ck_usage_tokens_nonneg` (`input_tokens >= 0`, `output_tokens >= 0`, `estimated_cost_usd >= 0`)
- **Savepoint Safety (`AUD-06`):** `IdempotencyRepository.acquire`, `ingest_event`, and `create_action` use `session.begin_nested()` savepoints so unique-constraint races do not wipe outer caller transactions.
- **Row-Level Locking (`AUD-01`, `AUD-03`):** `approve_action`, `execute_action`, and `promote_model` acquire `SELECT ... FOR UPDATE`.
- **Backup & Restore:** Verified live `backup-db.sh` (gzipped `pg_dump`) → `reset-dev.sh --yes` → clean `start-db.sh` → `restore-db.sh` (6.4K dump restored cleanly).
- **Earlier Real-Postgres Catch:** Live Playwright capture caught SQLAlchemy async FK insert-order failure in `LocalAuthProvider.register_tenant_owner` (fixed by flushing `tenant` and `user` before `membership`).

## Remaining Limitations
- Connection pool exhaustion (`pool_size=5, max_overflow=5`) and deadlock recovery under >50 concurrent writers were not load-tested locally.
- Migrations on large multi-million-row populated databases were not benchmarked (tested on empty and small seeded DBs only).
