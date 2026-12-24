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
