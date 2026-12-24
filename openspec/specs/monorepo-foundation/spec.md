# monorepo-foundation Specification

## Purpose
TBD - created by archiving change add-foundation-scaffold. Update Purpose after archive.
## Requirements
### Requirement: Monorepo Workspace Layout and Tooling
The repository SHALL organize code into the frozen monorepo layout (`apps/{api,web}`, `packages/{domain,database,contracts,agent-runtime}`, `ml/{datasets,features,training,evaluation}`, `infrastructure/{docker,scripts}`, `docs/{architecture,decisions,security}`, `scripts/`, `tests/`, `openspec/`) managed by `uv` (Python) and `pnpm` (JavaScript/TypeScript), with Ruff, `mypy --strict`, pytest, ESLint, Prettier, TypeScript strict mode, Vitest, and Playwright configured.

#### Scenario: Clean workspace validation passes
- **WHEN** a developer runs the documented lint, type-check, and unit-test commands across the `uv` and `pnpm` workspaces
- **THEN** Ruff, `mypy --strict`, ESLint, Prettier, `tsc --noEmit`, pytest, and Vitest all execute successfully against the scaffolded layout

#### Scenario: Disallowed frameworks and deferred services remain absent
- **WHEN** inspecting workspace dependencies and startup configuration
- **THEN** PydanticAI MUST NOT be installed, and Temporal, MLflow, Evidently, Grafana, Kafka, and Kubernetes MUST NOT be mandatory startup dependencies

### Requirement: Fail-Fast Configuration and Secret Hygiene
All runnable applications and workers SHALL validate environment configuration at startup using strict Pydantic v2 models (backend) and typed validators (frontend), and the repository SHALL commit no secrets or hardcoded LLM model names.

#### Scenario: Missing required environment variable fails fast
- **WHEN** the API or worker starts with a missing or malformed required configuration value (such as an invalid `DATABASE_URL` or missing production session secret)
- **THEN** startup fails immediately with a clear, non-secret validation error identifying the offending variable

#### Scenario: Example environment template is provided
- **WHEN** a new developer clones the repository
- **THEN** `.env.example` documents every supported configuration variable with safe non-secret defaults or placeholders, and `.gitignore` excludes local `.env` files

### Requirement: Continuous Integration Quality Gates
The repository SHALL provide an automated CI workflow that runs linting, static typing, tests, coverage checks (minimum 80% on core business logic), OpenAPI contract validation, build checks, and strict OpenSpec validation on changes targeting trunk.

#### Scenario: CI executes required quality checks
- **WHEN** a pull request is opened against trunk
- **THEN** CI runs Ruff, `mypy --strict`, pytest with core-logic coverage enforcement, OpenAPI export verification, ESLint, Prettier, `tsc --noEmit`, Vitest, Next.js build, Playwright smoke test, and `openspec validate --strict`

### Requirement: Architectural Decision Documentation
The repository SHALL document each Phase 0 architectural decision and every deviation from `prd.md` as an ADR under `docs/decisions/`.

#### Scenario: PRD overrides are explicitly recorded
- **WHEN** an engineer inspects `docs/decisions/`
- **THEN** ADRs exist for single-container Docker lifecycle scripts, LangGraph vs PydanticAI, SQLAlchemy 2 + Alembic, replaceable authentication abstraction, provider-agnostic LLM interface, deferred infrastructure boundaries, and the supply-chain disruption vertical scope

### Requirement: Mockoon Integration Test Harness and Documentation Verification
Integration tests for external HTTP dependencies (including OpenAI-compatible LLM/embedding endpoints and future external data/action adapters) SHALL use version-controlled **Mockoon** environment JSON definitions executed via `mockoon-cli`. Engineers and agents MUST consult **Context7 MCP** documentation when integrating new libraries or SDK APIs to avoid stale API usage.

#### Scenario: Mockoon serves deterministic HTTP mock fixtures during integration tests
- **WHEN** the integration test suite runs against the committed Mockoon environment under `tests/fixtures/mockoon/`
- **THEN** `mockoon-cli` serves deterministic OpenAI-compatible success, malformed-output, and error/timeout responses without contacting any paid external service

