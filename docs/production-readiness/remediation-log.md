# Remediation Log (`audit/production-readiness-v0.1`)

| Finding | Severity | Fix Applied | Regression Verification |
| --- | --- | --- | --- |
| AUD-01 | P0 | Added `SELECT ... FOR UPDATE` in `execute_action` (`routes_lifecycle.py`) | `test_concurrent_action_creation_and_execution_execute_once` (6 concurrent executes → `max(attempts)==1`) |
| AUD-02 | P0 | Wrapped event insert in `begin_nested()` savepoint + `IntegrityError` replay (`routes_lifecycle.py`) | `test_concurrent_duplicate_event_ingestion_no_500` (10 concurrent → 1 canonical event) |
| AUD-03 | P0 | Added `FOR UPDATE` + reject approving/rejecting already-executed action with `409` (`routes_lifecycle.py`) | `test_concurrent_action_creation_and_execution_execute_once` (`reappr.status_code == 409`) |
| AUD-04 | P0 | Added `tenant_id` column to `ml.model_versions` (`0004_hardening_constraints.py`) and enforced tenant filtering on list/create/promote | `test_cross_tenant_source_injection_and_model_isolation` |
| AUD-05 | P1 | Wrapped action insert in `begin_nested()` savepoint + `IntegrityError` replay/409 check (`routes_lifecycle.py`) | `test_concurrent_action_creation_and_execution_execute_once` (8 concurrent → 1 action) |
| AUD-06 | P1 | Replaced `session.rollback()` with `begin_nested()` savepoint in `IdempotencyRepository.acquire` (`repositories.py`) | `test_db_constraints_savepoint_and_latency_benchmark` |
| AUD-07 | P1 | Validated `body.source_id` ownership against `ctx.tenant_id` in `ingest_event` (`routes_lifecycle.py`) | `test_cross_tenant_source_injection_and_model_isolation` |
| AUD-08 | P1 | Added DNS resolution IP check in `validate_outbound_url` (`security.py`) and enforced it on `ingest_event.source_url` | `test_security_headers_display_name_and_event_ssrf` |
| AUD-09 | P1 | Added dummy Argon2id verify on unknown email (`auth.py`) and sliding-window rate limiter (`main.py`, `429`) | `test_db_constraints_savepoint_and_latency_benchmark` |
| AUD-10 | P1 | Added `display_name` to `AuthContext` and returned persisted `UserModel.display_name` from `/auth/me` | `test_security_headers_display_name_and_event_ssrf` |
| AUD-11 | P1 | Added security headers middleware (`nosniff`, `DENY`, `no-referrer`, `no-store`, `Permissions-Policy`, prod HSTS) + catch-all JSON error handler + OTel provider guard | `test_security_headers_display_name_and_event_ssrf` |
| AUD-12 | P1 | Eliminated N+1 evidence query in `list_investigations` with batched `IN (...)` query | Verified via unit/E2E & `mypy --strict` |
| AUD-13 | P1 | Added `OPENROUTER_API_KEY` and `MODEL_NAME` env alias fallback in `AppSettings` (`config.py`) | `test_config_normalizes_optional_urls_and_models` |
| AUD-14 | P2 | Added 6 PostgreSQL `CHECK` constraints (`0004_hardening_constraints.py`) | `test_db_constraints_savepoint_and_latency_benchmark` (`IntegrityError` on `-5`) |
| AUD-15 | P2 | Neutralized CSV formula prefixes, capped import batch at 1000 rows, added pagination on events/investigations | Code inspection + Phase 1 CSV import tests |
| AUD-16..18 | P2/P3 | Documented as explicit operational limitations (`InMemorySaver`, runtime `sys.path` in demo ML route, external scanner tools not installed locally) | See `production-readiness-matrix.md` |
