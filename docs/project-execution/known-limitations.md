# Known Limitations & Deferred Scope

## Deferred Infrastructure (Phase 0 Baseline)
The following components from `prd.md` are intentionally **not** deployed in Phase 0:
- Temporal Server (durable workflow orchestration — deferred until multi-step durable jobs exceed DB-backed execution)
- MLflow & Evidently (experiment tracking, registry, drift monitoring — deferred until Phase 8 real-data models exist)
- Grafana, Loki, Prometheus, Sentry (external monitoring stack — OTel interface defaults to no-op/console)
- SeaweedFS & Caddy (object storage & TLS reverse proxy — deferred until Phase 11/document upload needs)
- Kafka, Valkey, gVisor/Firecracker, Kubernetes (explicitly deferred/excluded in v1)

## Data & Predictive Claims
- Synthetic datasets verify domain logic, migrations, failure handling, and demos **only**. They do **not** validate real-world predictive accuracy.
- External live data feeds require documented licensing, rate limits, and reliability terms before activation.

## Local Development Constraints
- `postgres:16.10-alpine` is available locally as a lightweight image, but does **not** ship with `pgvector`; TradeShock uses the already-cached `pgvector/pgvector:pg16` image for vector-enabled migrations.
- Containerized `apps/api` and worker images use `python:3.12-slim` (already cached locally) rather than `python:3.12-alpine` to avoid slow native wheel compilation for `argon2-cffi`/`psycopg`/`pydantic-core` on constrained hardware.
- No live external supplier communications, purchasing, or payment execution is permitted autonomously.
