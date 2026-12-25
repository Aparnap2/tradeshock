# Operations Monitoring

## Signals
- **Health**: `/health/live`, `/health/ready` (DB latency exposed).
- **Logs**: structured JSON via structlog with correlation ID, tenant ID,
  route, status; secrets scrubbed. No bare prints in committed code.
- **Traces**: OpenTelemetry API/SDK interfaces (`OTEL_*` env); spans around HTTP calls.
- **Usage accounting**: every LLM/embedding call (incl. budget-rejected) writes
  an `observability.usage_records` row queryable at `GET /usage`.
- **Audit**: every consequential mutation (sync, ingest, investigate, reassess,
  approve, execute, promote, predict, monitor evaluate/ack/resolve, report
  export, document ingest/delete) writes an audit event.
- **Connector health**: `event_sources.status/last_error/consecutive_failures`
  + `connector_runs` history.
- **Monitoring product state**: rules/alerts/notifications tables + UI surface;
  alert storms are bounded by dedup/cooldown (see architecture doc).

## Suggested alerts (operator-configured today)
- `/health/ready` non-200 for >2 min.
- Any source with `consecutive_failures >= 3`.
- `usage_records.status='budget_exceeded'` spikes (live LLM misconfiguration).
- Loki/Grafana and Sentry remain deferred integrations (see project.md).
