# ADR-0006: Deferred Infrastructure Boundaries

- **Status:** Accepted
- **Date:** 2026-12-24

## Context
Deploying every technology named in `prd.md` during Phase 0 would consume excessive resources and delay the core supply-chain workflow.

## Decision
Defer until justified by a concrete operational requirement:
- Temporal Server
- MLflow and Evidently
- Grafana, Loki, Prometheus, Sentry
- SeaweedFS and Caddy
- Kafka, Valkey, gVisor/Firecracker, Kubernetes

Provide lightweight interfaces now (e.g., OpenTelemetry API with no-op/console default, checkpointing port with `InMemorySaver` and DB adapter boundary) without making these services mandatory for startup.

## Consequences
- Fast, low-RAM developer onboarding and clean future extension points.
