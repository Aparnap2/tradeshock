## 1. Architecture Decisions & Workspace Setup
- [x] 1.1 Write ADRs `0001`–`0007` in `docs/decisions/` and baseline architecture/security docs in `docs/architecture/` and `docs/security/`
- [x] 1.2 Create monorepo layout (`apps/`, `packages/`, `ml/`, `infrastructure/`, `docs/`, `scripts/`, `tests/`)
- [x] 1.3 Configure root `pyproject.toml` (`uv` workspace, Ruff, `mypy --strict`, pytest + coverage) and `pnpm-workspace.yaml` (ESLint, Prettier, TypeScript strict)
- [x] 1.4 Add `.env.example`, `.gitignore` (no committed secrets), and root `README.md` documenting setup and deferred infrastructure boundaries

## 2. Shared Contracts, Domain & Configuration
- [x] 2.1 Implement strict Pydantic v2 startup configuration (`packages/contracts` / `apps/api`) with fail-fast validation and no hardcoded LLM model names
- [x] 2.2 Define core domain ports and immutable types in `packages/domain` (`AuthContext`, `IdentityProvider`, RBAC roles, tenant-scoped errors, idempotency helpers)
- [x] 2.3 Define shared API/event/health/auth/usage Pydantic v2 schemas in `packages/contracts`

## 3. Database Foundation
- [x] 3.1 Set up SQLAlchemy 2 async/sync engine, session factory, and tenant-scoped repository base in `packages/database`
- [x] 3.2 Configure Alembic and create initial reversible migration enabling `pgvector` and creating `identity` (`tenants`, `users`, `memberships`, `sessions`), `audit` (`audit_events`), and `observability` (`idempotency_keys`, `usage_records`) schemas
- [x] 3.3 Write integration tests verifying upgrade/downgrade from an empty database, unique idempotency enforcement, and cross-tenant isolation

## 4. Observability & FastAPI Application
- [x] 4.1 Implement structured JSON logging with `X-Correlation-ID` middleware and OpenTelemetry tracer/meter interfaces (no-op/console default, optional OTLP export)
- [x] 4.2 Implement `apps/api` FastAPI app with `/api/v1/health/live`, `/api/v1/health/ready`, `/api/v1/auth/*` endpoints, idempotency guard helper, and OpenAPI schema generation
- [x] 4.3 Add bounded HTTP/external-call timeout configuration and structured error handler responses (no swallowed exceptions or leaked secrets)

## 5. Authentication & Authorization Foundation
- [x] 5.1 Implement `LocalAuthProvider` with Argon2id password hashing, hashed opaque session tokens, cookie/short-lived bearer credential support, expiry, and revocation
- [x] 5.2 Enforce tenant resolution strictly from validated credentials and RBAC permission dependencies on protected routes
- [x] 5.3 Record auth/admin events in `audit.audit_events` and write unit/integration/security tests covering wrong password, expired/revoked session, role denial, and cross-tenant access denial

## 6. LangGraph Agent Runtime Skeleton
- [x] 6.1 Implement `packages/agent-runtime` using LangGraph with typed Pydantic v2 state, deterministic-first conditional routing, checkpoint interface, and interrupt placeholder (do not install PydanticAI)
- [x] 6.2 Implement provider-agnostic `LLMProvider` and `EmbeddingProvider` protocols (verified via Context7 MCP docs) with OpenAI-compatible/Ollama adapter, timeouts, token budgets, retry limits, structured output validation, usage/cost recording, and typed provider error handling
- [x] 6.3 Add minimal worker entrypoint skeleton that runs without requiring Temporal or a paid LLM provider, plus unit/failure-injection tests using mocked providers

## 7. Next.js Web Shell
- [x] 7.1 Scaffold `apps/web` (Next.js App Router, TypeScript strict, ESLint, Prettier, Vitest, Playwright)
- [x] 7.2 Add validated env config, typed API client aligned with OpenAPI contract, login/session shell, and API health status view with zero hardcoded demo metrics
- [x] 7.3 Add Vitest unit tests and a Playwright smoke test covering initial load and auth/health state

## 8. Local Container Lifecycle Scripts
- [x] 8.1 Create Dockerfiles in `infrastructure/docker/` for API and worker (non-root user, pinned base images) and shared helpers in `infrastructure/scripts/`
- [x] 8.2 Implement executable scripts: `scripts/start-db.sh`, `scripts/stop-db.sh`, `scripts/start-api.sh`, `scripts/stop-api.sh`, `scripts/start-worker.sh`, `scripts/stop-worker.sh`, `scripts/status.sh`, `scripts/reset-dev.sh`
- [x] 8.3 Verify scripts handle missing Docker, already-running/stopped containers, native/remote `DATABASE_URL` overrides, and confirmation guard on `reset-dev.sh`

## 9. CI, Testing & Verification
- [x] 9.1 Add CI workflow running Ruff, `mypy --strict`, pytest (enforcing ≥80% coverage on core business logic), OpenAPI export check, ESLint, Prettier, `tsc --noEmit`, Vitest, Next.js build, Playwright smoke test, and `openspec validate --strict`
- [x] 9.2 Add Mockoon environment JSON fixtures (`tests/fixtures/mockoon/`) and integration/failure-injection/contract tests covering OpenAI-compatible success, malformed output, timeout/retry, duplicate idempotency keys, and DB readiness failure
- [x] 9.3 Run full verification suite and confirm clean startup from an empty database without deferred services (Temporal, MLflow, Evidently, Grafana, Kafka)
