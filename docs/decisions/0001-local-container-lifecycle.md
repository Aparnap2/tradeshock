# ADR-0001: Local Container Lifecycle Scripts

- **Status:** Accepted (supersedes `prd.md` §16.2, §22 Docker Compose local dev default)
- **Date:** 2026-12-24

## Context
Local development machines have finite RAM, and running PostgreSQL, API, web, and worker containers simultaneously slows development or causes OOM failures.

## Decision
- Use individual container lifecycle scripts under `scripts/` (`start-db.sh`, `stop-db.sh`, `start-api.sh`, `stop-api.sh`, `start-worker.sh`, `stop-worker.sh`, `status.sh`, `reset-dev.sh`) instead of requiring Docker Compose locally.
- Default local workflow: run API, web, and worker as host processes; run PostgreSQL 16 (`pgvector/pgvector:pg16`, already cached locally when available) in a single Docker container.
- Support native or remote PostgreSQL via `DATABASE_URL`.
- Prefer existing locally cached Alpine/slim images (`alpine:3.20.3`, `python:3.12-slim`, `mockoon/cli:9.5.0`) before pulling new tags.
- Production and CI may run concurrent containers where resources permit. Do not introduce Kubernetes.

## Consequences
- Lower local RAM footprint and explicit container lifecycle control.
- Slightly more explicit start/stop commands documented in `README.md`.
