# TradeShock Architecture & Static Audit Report (v0.1.0 Baseline `255135f`)

> Audit conducted on branch `audit/production-readiness-v0.1` against commit `255135f` without modifying `main`. Findings are grounded in direct inspection of source files and live PostgreSQL 16 testing.

## Severity Rubric (OWASP ASVS L1 Baseline + Selective L2)
- **P0 (Critical):** Security vulnerability, cross-tenant exposure, data corruption, unauthorized/duplicate execution.
- **P1 (High):** Recovery failure, concurrency race condition, missing security headers, auth/enumeration/SSRF gap, N+1 or contract mismatch.
- **P2 (Medium):** Missing DB-level CHECK constraints, operational ergonomics, unhandled exception JSON formatting, pagination.
- **P3 (Low):** Maintainability, test hygiene, documentation polish.

## Confirmed Findings

| ID | Severity | Area | File | Defect & Impact |
| --- | --- | --- | --- | --- |
| AUD-01 | **P0** | Concurrency / Execution | `apps/api/src/tradeshock_api/routes_lifecycle.py` | `execute_action` checks `execution_status == "executed"` without `SELECT ... FOR UPDATE` row lock → concurrent execute requests can double-execute the same action. |
| AUD-02 | **P0** | Concurrency / Event Dedup | `apps/api/src/tradeshock_api/routes_lifecycle.py` | `ingest_event` performs SELECT-then-INSERT without handling `IntegrityError` → concurrent duplicate event ingestion can return HTTP 500. |
| AUD-03 | **P0** | Concurrency / Approvals | `apps/api/src/tradeshock_api/routes_lifecycle.py` | `approve_action` lacks `FOR UPDATE`, allows re-approving/rejecting an already-`executed` action, and does not enforce explicit state guards. |
| AUD-04 | **P0** | Tenant Isolation / ML | `packages/database/src/tradeshock_database/lifecycle_models.py`, `routes_lifecycle.py` | `ml.model_versions` lacks `tenant_id`; any tenant's `owner` can list/promote models across tenants. |
| AUD-05 | **P1** | Concurrency / Idempotency | `apps/api/src/tradeshock_api/routes_lifecycle.py` | `create_action` performs SELECT-then-INSERT without handling `IntegrityError` under concurrent duplicate `idempotency_key`. |
| AUD-06 | **P1** | Transaction Safety | `packages/database/src/tradeshock_database/repositories.py` | `IdempotencyRepository.acquire` calls `session.rollback()` on `IntegrityError`, wiping uncommitted caller work in the same transaction instead of using a savepoint (`begin_nested()`). |
| AUD-07 | **P1** | Tenant Isolation / IDOR | `apps/api/src/tradeshock_api/routes_lifecycle.py` | `ingest_event` accepts arbitrary `body.source_id` without verifying it belongs to `ctx.tenant_id` (cross-tenant FK reference injection). |
| AUD-08 | **P1** | SSRF Defense | `packages/domain/src/tradeshock_domain/security.py`, `routes_lifecycle.py` | `validate_outbound_url` checks IP literals only (does not reject DNS-resolved private/loopback/metadata IPs), and `ingest_event` does not validate `body.source_url`. |
| AUD-09 | **P1** | Auth / Enumeration & Brute Force | `apps/api/src/tradeshock_api/auth.py`, `main.py` | Login skips Argon2id hashing when email does not exist (timing side-channel enabling account enumeration); no in-process brute-force rate limit on `/api/v1/auth/login` or `/register`. |
| AUD-10 | **P1** | Auth / Contract Mismatch | `apps/api/src/tradeshock_api/main.py` | `GET /api/v1/auth/me` returns `ctx.email.split("@")[0]` instead of persisted `UserModel.display_name`. |
| AUD-11 | **P1** | Security Headers & Error Envelope | `apps/api/src/tradeshock_api/main.py` | Missing `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Cache-Control: no-store` headers, and no global catch-all JSON error handler returning `correlation_id`. |
| AUD-12 | **P1** | Performance (N+1) | `apps/api/src/tradeshock_api/routes_lifecycle.py` | `list_investigations` fires 1 query per investigation for `EvidenceItemModel` (N+1). |
| AUD-13 | **P1** | Config / Env Alignment | `packages/contracts/src/tradeshock_contracts/config.py` | Local `.env` defines `OPENROUTER_API_KEY` and `MODEL_NAME`, which `AppSettings` ignores (only reads `LLM_*`). |
| AUD-14 | **P2** | DB Check Constraints | `packages/database/alembic/versions/0002_supply_chain_domain.py`, `0003_lifecycle_schemas.py` | Missing PostgreSQL CHECK constraints for non-negative quantities/costs/token counts and `on_time_rate BETWEEN 0 AND 1`. |
| AUD-15 | **P2** | CSV Formula Injection & Pagination | `packages/database/src/tradeshock_database/supply_chain_repo.py`, `apps/api/src/tradeshock_api/*` | Supplier CSV import does not neutralize leading spreadsheet formula characters (`=`, `+`, `-`, `@`) or bound max row count; list endpoints lack `limit`/`offset` pagination. |
| AUD-16 | **P2** | Runtime Hygiene | `apps/api/src/tradeshock_api/routes_lifecycle.py` | `register_synthetic_ml_candidate` mutates `sys.path` at request time instead of clean import/packaging. |
| AUD-17 | **P2** | Durability Limitation | `packages/agent-runtime/src/tradeshock_agent_runtime/investigation_graph.py` | Investigation LangGraph uses `InMemorySaver`; checkpoints do not survive API process restarts (documented; PostgresSaver deferred until durable worker phase). |
| AUD-18 | **P3** | Test / Tooling Hygiene | Local environment | `pip-audit`, `bandit`, `trivy`, `semgrep`, `gitleaks` are not installed locally; `httpx` emitted 1 deprecation warning for per-request `cookies={}` in `test_auth_and_api.py`. |

## Reconciled PRD vs Implementation Notes
- `prd.md` calls for Temporal, MLflow, Evidently, Grafana/Loki, Sentry, SeaweedFS, Caddy; these remain **intentionally deferred** per ADR-0006.
- `prd.md` requires no fabricated metrics, deterministic calculations, human approval bound to payload hash, and strict tenant isolation — all honored except the concrete defects AUD-01–AUD-16 listed above.
- **No production-readiness certification or SOC 2 claim is made.**
