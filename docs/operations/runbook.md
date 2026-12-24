# Operations, Deployment & Incident Runbook (Phase 11)

## Deployment Topology (Single-Host or Managed)
- **Database:** PostgreSQL 16 with `pgvector` (`pgvector/pgvector:pg16`), backed up daily via `./scripts/backup-db.sh`.
- **API:** FastAPI (`uvicorn tradeshock_api.main:app --host 0.0.0.0 --port 8000`) — non-root container or host process.
- **Web:** Next.js production server (`pnpm build:web && pnpm --filter @tradeshock/web start`).
- **Worker:** `python -m tradeshock_agent_runtime.worker` (runs cleanly without Temporal or paid LLM keys).
- **Mandatory Production Env:** `ENVIRONMENT=production`, random 32+ char `SESSION_SECRET`, `SESSION_COOKIE_SECURE=true`, TLS termination via reverse proxy, `DATABASE_URL`.

## Migrations & Rollback
```bash
uv run alembic -c packages/database/alembic.ini upgrade head
# Rollback one revision:
uv run alembic -c packages/database/alembic.ini downgrade -1
```

## Backup & Restore
```bash
./scripts/backup-db.sh
./scripts/restore-db.sh .backups/<file>.sql.gz
```

## Incident Response Checklist
1. Check `/api/v1/health/live` and `/api/v1/health/ready`.
2. Inspect structured JSON logs by `correlation_id`.
3. Inspect `audit.audit_events` for `action.policy_denied`, `auth.access_denied`, or failed executions.
4. For bad deployments: roll back application image first, then roll back Alembic revision only if backwards-incompatible.
5. For suspected credential compromise: rotate `SESSION_SECRET` and revoke affected `identity.sessions` rows.

## v0.2 operations

### Start the stack
```bash
DB_PORT=5439 ./scripts/start-db.sh          # pgvector/pgvector:pg16
DATABASE_URL=postgresql+psycopg://tradeshock:<pw>@127.0.0.1:5439/tradeshock \
  uv run --no-sync alembic -c packages/database/alembic.ini upgrade head
DATABASE_URL=... uv run --no-sync uvicorn tradeshock_api.main:app --port 8000
pnpm --filter @tradeshock/web build && pnpm --filter @tradeshock/web start
```

### Connector failures
`sources.status=degraded` + `consecutive_failures` + `last_error`, and a
`failed` row in `sources.connector_runs` with `errors_json`. Check
`GET /sources/{id}/runs`. Common causes: DNS/TLS failure, HTTP 4xx/5xx after
retries, response >2 MB, invalid payload. Fix the endpoint or disable the source;
successful sync resets the counters.

### Monitoring evaluation (scheduled)
Point cron/a worker at `POST /api/v1/monitoring/evaluate` (analyst token) every
N minutes; event-driven evaluation already covers ingest/sync/reassess paths.

### Live LLM (optional)
Set `AGENT_LIVE_LLM_ENABLED=true` plus provider env (`LLM_*` / `GROQ_*` /
`OPENROUTER_API_KEY`). Default remains deterministic `MOCK_LLM`. Watch
`GET /usage` and investigation `engine_mode`/`failure_reason` after enabling.

### Health
`GET /health/live` (process), `GET /health/ready` (DB SELECT 1 with latency).
Correlation IDs are echoed in `X-Correlation-ID` and stored on audit/usage rows.
