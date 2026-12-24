## Why
TradeShock currently consists only of [prd.md](../../../prd.md) and an initialized `openspec/` directory. Before implementing supply-chain disruption workflows, the repository needs a minimal, reproducible, resource-constrained Phase 0 foundation that establishes monorepo structure, strict typing/linting/testing, tenant-isolated persistence, authentication abstraction, a LangGraph runtime skeleton, structured observability, and CI—without prematurely deploying heavy operational infrastructure.

## What Changes
- Establish the monorepo directory structure (`apps/{api,web}`, `packages/{domain,database,contracts,agent-runtime}`, `ml/{datasets,features,training,evaluation}`, `infrastructure/{docker,scripts}`, `docs/{architecture,decisions,security}`, `scripts/`, `tests/`) with `uv` and `pnpm` workspaces.
- Add a minimal **FastAPI** application (`apps/api`) with versioned `/api/v1/*` routing, OpenAPI documentation, fail-fast Pydantic v2 environment configuration, health/readiness endpoints, structured logging with correlation IDs, and OpenTelemetry instrumentation interfaces.
- Add a minimal **Next.js + TypeScript strict** application shell (`apps/web`) wired to the API contract, with environment validation, ESLint, Prettier, Vitest, and Playwright smoke-test scaffolding.
- Add **PostgreSQL + `pgvector`** persistence (`packages/database`) using **SQLAlchemy 2** and reversible **Alembic** migrations for Phase 0 schemas (`identity`, `audit`, `observability`), UUID primary keys, explicit `tenant_id` scoping, and idempotency key constraints.
- Add a **replaceable authentication and authorization foundation** (`apps/api`, `packages/domain`): email/password auth with **Argon2id** hashing, secure session management, short-lived access credentials where applicable, RBAC, and enforced tenant isolation.
- Add a **LangGraph orchestration skeleton** (`packages/agent-runtime`) with typed Pydantic v2 state/contracts, deterministic-first execution boundaries, a checkpointing interface, and a provider-agnostic **LLM & embedding interface** (configurable OpenAI-compatible endpoint / Ollama) with timeouts, token budgets, retry limits, structured output validation, and usage/cost tracking. **BREAKING vs PRD §7.1/§22:** supersedes PydanticAI with LangGraph; PydanticAI MUST NOT be installed.
- Add **resource-constrained single-container Docker lifecycle scripts** (`scripts/start-db.sh`, `stop-db.sh`, `start-api.sh`, `stop-api.sh`, `start-worker.sh`, `stop-worker.sh`, `status.sh`, `reset-dev.sh`). **BREAKING vs PRD §16.2/§22:** supersedes Docker Compose as the default local dev workflow. Support native or remote dependencies when the host cannot run multiple containers concurrently.
- Add **CI workflow** enforcing Ruff, `mypy --strict`, pytest (with 80% coverage target on core business logic), ESLint, Prettier, TypeScript checks, Vitest, Playwright smoke check, build checks, and `openspec validate --strict`.
- Record Phase 0 **Architecture Decision Records (ADRs)** in `docs/decisions/` covering Docker orchestration, LangGraph vs PydanticAI, deferred infrastructure, auth abstraction, LLM provider abstraction, and supply-chain vertical scope.
- **Explicit Phase 0 deferrals:** Temporal Server, MLflow, Evidently, Grafana/Loki, Sentry, SeaweedFS, Caddy, Kafka, Valkey, gVisor/Firecracker, and Kubernetes are NOT deployed and MUST NOT be required to start the API, web app, or worker skeleton.

## Impact
- Affected specs (new capabilities):
  - `monorepo-foundation`
  - `local-runtime-scripts`
  - `tenant-auth`
  - `database-foundation`
  - `agent-runtime`
  - `observability-foundation`
  - `web-shell`
- Affected code: greenfield repository scaffold across `apps/`, `packages/`, `ml/`, `infrastructure/`, `docs/`, `scripts/`, `tests/`, `.github/workflows/`, `pyproject.toml`, `pnpm-workspace.yaml`, `.env.example`, and `README.md`.
- No existing runtime code or specs are modified or removed.
