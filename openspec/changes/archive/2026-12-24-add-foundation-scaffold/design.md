## Context
TradeShock's [prd.md](../../../prd.md) v1.0 describes a full modular-monolith platform targeting US importers and distributors. Two constraints govern Phase 0:
1. **Local machine resource constraints** — local development must not require running a large Docker Compose stack simultaneously.
2. **Delivery focus** — the differentiator is the investigation and decision engine (`Event → Business context → Investigation → Evidence → Impact calculation → Recommendation → Human approval → Execution → Verification`), not infrastructure sprawl.

This design reconciles the PRD with frozen Phase 0 decisions before any implementation code is written.

## Goals / Non-Goals
- **Goals:**
  - Minimal, runnable vertical foundation: FastAPI API + Next.js web shell + PostgreSQL (`pgvector`) + SQLAlchemy 2/Alembic + LangGraph skeleton + auth abstraction + observability interfaces.
  - Strict engineering guardrails from day one: `uv`, `pnpm`, Ruff, `mypy --strict`, pytest (80% core coverage), ESLint, Prettier, Vitest, Playwright, OpenAPI, OpenSpec `--strict`, Conventional Commits.
  - Complete tenant isolation and idempotency primitives before domain data tables arrive in Phase 1.
  - Single-container Docker lifecycle scripts compatible with native or remote dev dependencies.
  - Documented ADRs explaining every deviation from the PRD.
- **Non-Goals:**
  - Implementing business data import (Phase 1), event connectors (Phase 2), full investigation workflows (Phase 3), ML training (Phase 4), or Docker execution sandbox (Phase 5).
  - Deploying Temporal, MLflow, Evidently, Grafana/Loki, Sentry, SeaweedFS, Caddy, Kafka, Valkey, or Kubernetes.
  - Installing PydanticAI alongside LangGraph.
  - Integrating a paid identity provider or requiring a paid LLM key to run deterministic workflows or tests.

## Decisions

### 1. Reconciling PRD Deviations (ADRs in `docs/decisions/`)
| Topic | PRD v1.0 Default | Frozen Phase 0 Decision | ADR |
| --- | --- | --- | --- |
| Local Docker orchestration | Docker Compose | Individual container scripts (`scripts/*.sh`); concurrent containers allowed in CI/prod | `0001-local-container-lifecycle.md` |
| Agent orchestration | PydanticAI | **LangGraph** + Pydantic v2 for validation/structured outputs (no PydanticAI) | `0002-langgraph-agent-runtime.md` |
| ORM & migrations | Unspecified | SQLAlchemy 2 + Alembic (reversible where practical) | `0003-database-sqlalchemy-alembic.md` |
| Authentication | Unspecified | Replaceable IdP port; MVP email/password + Argon2id + secure sessions + RBAC | `0004-replaceable-auth-abstraction.md` |
| LLM providers | Provider abstraction | OpenAI-compatible HTTP endpoint (Ollama local / hosted cloud) + configurable embeddings | `0005-llm-provider-abstraction.md` |
| Deferred infrastructure | Listed in Phase 0/stack | Temporal, MLflow, Evidently, Grafana, etc. deferred behind interfaces | `0006-deferred-infrastructure-boundaries.md` |
| Initial vertical & dataset | Candidate segments | Supply-chain disruption intelligence; labelled synthetic data + licensed public events | `0007-supply-chain-vertical-scope.md` |

### 2. Monorepo Layout & Dependency Boundaries
```text
tradeshock/
├── apps/
│   ├── api/            # FastAPI HTTP layer, middleware, /api/v1 routes, OpenAPI
│   └── web/            # Next.js (App Router) + TS strict shell
├── packages/
│   ├── domain/         # Pure domain types, rules, auth/IdP & policy ports, deterministic helpers
│   ├── database/       # SQLAlchemy 2 models, session factory, tenant scoping, Alembic migrations
│   ├── contracts/      # Pydantic v2 API/event/workflow schemas shared across apps & worker
│   └── agent-runtime/  # LangGraph skeleton, checkpoint port, LLM provider adapter, worker entrypoint
├── ml/                 # Placeholder structure (datasets, features, training, evaluation)
├── infrastructure/
│   ├── docker/         # Minimal Dockerfiles for db/api/worker (no mandatory compose)
│   └── scripts/        # Shared shell helpers (env loading, health waits, safety checks)
├── docs/
│   ├── architecture/
│   ├── decisions/      # ADRs 0001–0007
│   └── security/       # Initial threat notes & permission matrix baseline
├── scripts/            # Developer lifecycle scripts (start-*/stop-*/status/reset-dev)
├── tests/              # unit/, integration/, contract/, failure/, e2e/
├── openspec/
├── pyproject.toml      # uv workspace root
├── pnpm-workspace.yaml # pnpm workspace root
├── .env.example        # Documented non-secret defaults
└── README.md
```
**Dependency rule:** `packages/domain` has zero framework/DB/LLM dependencies. `packages/contracts` depends only on Pydantic v2 / stdlib. `packages/database` depends on `domain` + SQLAlchemy/Alembic. `packages/agent-runtime` depends on `domain` + `contracts` + LangGraph. `apps/api` composes these packages.

### 3. Resource-Constrained Local Execution Model
- Default local workflow: run API (`uv run`), web (`pnpm dev`), and worker (`uv run`) as **host processes**, and run PostgreSQL 16 (`pgvector/pgvector:pg16`, pinned tag) in a single Docker container via `./scripts/start-db.sh`.
- Because running PostgreSQL, API, and worker containers simultaneously may exceed local RAM, scripts start/stop **one named container at a time** with explicit memory/CPU defaults and clean status reporting.
- Prefer existing locally cached Alpine/slim images (`alpine:3.20.3`, `python:3.12-slim`, `mockoon/cli:9.5.0`, and `pgvector/pgvector:pg16` for PostgreSQL with `pgvector`; `postgres:16.10-alpine` is documented as a lighter fallback only when `pgvector` is not needed). Do not pull redundant images unnecessarily.
- `DATABASE_URL` accepts any PostgreSQL 16+ instance (local Docker container from `scripts/start-db.sh`, native PostgreSQL install, or remote dev database).
- `scripts/reset-dev.sh` requires explicit confirmation (or `--yes`) before destroying local dev volumes/data.
- CI uses isolated service containers (e.g., `pgvector/pgvector:pg16`) where resources allow.
- External HTTP dependencies in integration and failure-injection tests (OpenAI-compatible LLM endpoints, embedding APIs, future external trade/supplier APIs) are mocked using **Mockoon** (`mockoon-cli`) with version-controlled JSON environment files under `tests/fixtures/mockoon/`.
- New framework/library integrations MUST be checked against **Context7 MCP** documentation during implementation to prevent stale API assumptions.

### 4. Tenant Isolation & Authentication Architecture
- Define an `IdentityProvider` protocol in `packages/domain` with an MVP `LocalAuthProvider` implementation backed by PostgreSQL (`identity.tenants`, `identity.users`, `identity.memberships`, `identity.sessions`, `identity.roles`).
- Hash passwords with **Argon2id** (`argon2-cffi`). Sessions store opaque **hashed** tokens (never raw tokens) with expiry, revocation, and `HttpOnly` + `SameSite` cookies (`Secure` outside local HTTP dev). Support short-lived access tokens where API clients require bearer auth.
- Every tenant-scoped request resolves an immutable `AuthContext(user_id, tenant_id, role, session_id, correlation_id)` from validated credentials; client-supplied tenant IDs in headers/bodies are rejected or never trusted as authority.
- Enforce tenant scoping in `packages/database` repositories (mandatory `tenant_id` filter) AND prepare for PostgreSQL Row-Level Security (RLS) policies on tenant-owned tables so accidental unscoped queries fail closed.

### 5. Database Phase 0 Schema Scope
Keep Phase 0 schema strictly foundational so Phase 1 can add supply-chain tables (`suppliers`, `products`, `skus`, `purchase_orders`, `inventory_positions`, `shipments`, etc.) cleanly:
- `identity`: `tenants`, `users`, `memberships`, `sessions`
- `audit`: `audit_events` (append-oriented record of auth/admin/system actions with actor, tenant, correlation ID, payload hash, timestamp)
- `observability`: `idempotency_keys` (unique `(tenant_id, scope, key)` with request hash, status, response snapshot, expiry) and `usage_records` (LLM/token/cost accounting primitive)
- Enable `pgvector` extension via migration (gracefully checked in migration docs/image) without prematurely creating domain embedding tables.
- All migrations MUST support both `upgrade` and `downgrade` cleanly from an empty database.

### 6. LangGraph Runtime & Provider-Agnostic LLM Boundary
- Provide a minimal, typed `InvestigationSkeletonState` (Pydantic v2) and a 3-node compiled `StateGraph` demonstrating: deterministic pre-check → conditional route (skip LLM when deterministic path suffices) → bounded stub/approval interrupt placeholder.
- Define a `CheckpointerFactory` interface with an in-memory checkpointer for unit tests and a PostgreSQL checkpointer adapter boundary for durable runs (wired when workflows persist).
- Define an `LLMProvider` protocol supporting OpenAI-compatible HTTP endpoints (Ollama locally, hosted providers in prod) and a separate `EmbeddingProvider` protocol.
- Enforce at the provider adapter layer: explicit timeout, max retries with exponential backoff, token budget guard, Pydantic v2 structured-output validation, typed provider errors, and `usage_records` cost/token emission.
- Model names come strictly from configuration (`LLM_MODEL`, `EMBEDDING_MODEL`, etc.); missing LLM credentials MUST NOT prevent API startup, deterministic endpoints, or unit tests.

### 7. Observability Without Heavy Backends
- Emit JSON structured logs (e.g., `structlog`) with `timestamp`, `level`, `service`, `correlation_id`, `tenant_id` (when authenticated), and event fields. Propagate `X-Correlation-ID` on every HTTP request/response and into worker/graph context.
- Initialize OpenTelemetry tracer/meter API interfaces with a no-op/console exporter by default and optional OTLP endpoint via env var. No collector/Grafana is required locally.
- Expose `/api/v1/health/live` (process up, no external deps) and `/api/v1/health/ready` (checks DB connectivity with bounded timeout).

## Risks / Trade-offs
- **Single-container local dev friction** → Mitigation: clear `README.md` runbooks showing both host-process (`uv run` / `pnpm dev`) + DB-container mode and full native/remote DB fallback.
- **Argon2id CPU/memory parameters** → Mitigation: tune safe OWASP-compliant defaults configurable via env for constrained machines while forbidding weak fallbacks in production mode.
- **OpenTelemetry / `pgvector` optionality** → Mitigation: OTel defaults to no-op/console exporter; use a standard `pgvector/pgvector` Postgres image for `start-db.sh` and CI.
- **Scope creep into Phase 1/3** → Mitigation: keep domain/graph/web strictly to Phase 0 foundation; defer domain tables, connectors, Temporal, MLflow, Evidently, Grafana, and sandbox runner.

## Migration Plan
Greenfield repository—no data migration or rollback of existing services is required. If Phase 0 scaffolding needs revision, revert on the feature branch prior to merging to trunk.

## Open Questions
- None blocking approval. Resolved defaults: PostgreSQL pinned to `pgvector/pgvector:pg16`; default local dev runs API/web/worker on host with PostgreSQL in one container; Context7 MCP used for library docs lookup; Mockoon (`mockoon-cli`) used for HTTP integration test mocks.
