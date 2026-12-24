# Adversarial Stress Test Report

## Executed Against Real PostgreSQL 16 (`tests/adversarial/test_postgres_stress_and_races.py`)

| Test Case | Before Remediation | After Remediation |
| --- | --- | --- |
| 10× concurrent duplicate `POST /api/v1/events/ingest` | Passed (1 canonical event) | **Passed** (`10×201`, `1` canonical event; savepoint guard active) |
| 8× concurrent duplicate `POST /api/v1/actions` + 6× concurrent `execute` | **FAILED** (re-approval of executed action returned `200`) | **Passed** (`1` action, `max(attempts)==1`, re-approval rejected with `409`) |
| Cross-tenant `source_id` injection + ML model cross-tenant list/promote | **FAILED** (Tenant B linked event to Tenant A `source_id`, `201`) | **Passed** (`404` on foreign `source_id`; Tenant B isolated from Tenant A ML models) |
| Security headers, persisted `display_name`, SSRF `source_url` | **FAILED** (missing `nosniff`/`DENY`/`no-referrer`, fake display_name, SSRF allowed) | **Passed** (all headers present, real `display_name`, SSRF rejected `403`) |
| Savepoint isolation, `pgvector`, numeric precision, negative `CHECK`, login brute-force `429` | Not tested | **Passed** (`IntegrityError` on `-5`, `429` returned on burst of 32 logins) |
| Live Mockoon CLI (200 structured JSON, embeddings, malformed JSON, 503 retries) | Passed | **Passed** |

## Unit & Domain Adversarial Suite (`uv run pytest --cov`)
- `34 passed, 0 failed` (6 PostgreSQL-only tests skipped when `TEST_POSTGRES_URL` is unset; all 6 verified separately against live PG16).
- Total coverage: **81%+** (core domain modules: `events` 100%, `impact` 100%, `recommendations` 100%, `synthetic` 100%, `auth` 100%, `idempotency` 100%, `exposure` 96%, `supply_chain` 94%, `policies` 89%, `security` 85%).
