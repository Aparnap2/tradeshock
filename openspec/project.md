# Project Context

## Purpose
**TradeShock** — *From external signals to verified business action.*

An event-driven, context-aware, agentic B2B decision intelligence platform (OSS-first, self-hostable) that continuously monitors external and internal signals, investigates operational impact against a company's live business context, quantifies exposure deterministically, predicts risks with evaluated ML models, runs scenario simulations, recommends evidence-backed actions, executes human-approved writes, and verifies outcomes.

- **Initial vertical:** Supply-chain disruption intelligence — specifically a critical supplier disruption affecting inventory availability, procurement commitments, and operations.
- **Initial market / ICP:** US-based small and midsize importers and distributors with international supplier dependencies.
- **Primary persona:** Procurement / Operations Manager (secondary: business owners, risk analysts, finance managers).
- **Initial autonomy:** Read, investigate, analyze, and recommend autonomously; consequential writes require explicit human approval.
- **Initial datasets:** Clearly labelled synthetic supplier/PO/inventory/shipment records and synthetic test scenarios, combined with appropriately licensed public geopolitical/supply-chain events and public company/financial information where licensing permits. Never claim real predictive performance from synthetic data.
- **Product lifecycle:** `Event → Business context → Investigation → Evidence → Impact calculation → Recommendation → Human approval → Execution → Verification`.
- **Authoritative baseline:** [prd.md](../prd.md) (v1.0), updated by the frozen Phase 0 decisions recorded below and in future ADRs under `docs/decisions/`.

## Tech Stack
Frozen Phase 0 baseline (exact package versions and licenses pinned/verified during implementation):

| Area | Decision |
| --- | --- |
| Architecture | Event-driven modular monolith (no Kubernetes, no Kafka, no microservices in v1) |
| Python package manager | `uv` |
| JavaScript package manager | `pnpm` |
| Backend | FastAPI (Python 3.12+) |
| Frontend | Next.js + TypeScript (strict mode) |
| Agent orchestration | **LangGraph** (supersedes PydanticAI in PRD; do not install PydanticAI) |
| Validation & contracts | Pydantic v2 (backend & structured LLM outputs), OpenAPI |
| ORM & migrations | SQLAlchemy 2 + Alembic |
| Database & vector search | PostgreSQL 16 (`pgvector/pgvector:pg16` pinned) + `pgvector` (relational tables are authoritative; pgvector is retrieval only) |
| LLM provider layer | Provider-agnostic OpenAI-compatible endpoint (Ollama for local dev; hosted OpenAI-compatible for cloud); configurable embeddings; no hardcoded model names |
| Backend linting & typing | Ruff + `mypy --strict` |
| Backend testing | `pytest` |
| Frontend linting & formatting | ESLint + Prettier |
| Frontend testing | Vitest + Playwright (E2E) |
| Integration mocking | Mockoon (`mockoon-cli` with version-controlled JSON environments under `tests/fixtures/mockoon/`) |
| Documentation verification | Context7 MCP for up-to-date library/SDK/framework docs before writing new library code |
| Observability | Structured logging (with correlation IDs) + OpenTelemetry interfaces |
| Local container lifecycle | Individual Docker containers via `scripts/*.sh` (no mandatory Docker Compose locally) |

**Deferred until first real use case (not required to boot Phase 0):** Temporal Server, MLflow, Evidently, Grafana/Loki, Sentry, SeaweedFS, Caddy, Kafka, Valkey, gVisor/Firecracker, Kubernetes. Define clean integration boundaries now without making them mandatory startup dependencies.

## Project Conventions

### Code Style
- Strict static typing everywhere: `mypy --strict` on Python, TypeScript strict mode (`tsc --noEmit`, no `any`).
- Validate all external/API boundaries with Pydantic v2 (backend) and typed schemas (frontend).
- Five governing principles:
  1. **Context before intelligence** — understand the business before interpreting events.
  2. **Evidence before conclusions** — no unsupported business claims.
  3. **Deterministic calculations before LLM-generated numbers** — currency-safe decimal/integer minor-unit arithmetic in Python; never let LLMs compute authoritative numbers.
  4. **Autonomy within boundaries** — bounded agent tools, budgets, and policy enforcement outside the LLM.
  5. **Recovery before perfection** — detectable, recoverable, auditable failures.
- Explicit missing-data policy: never silently substitute missing inventory/PO values with `0`, missing dates with estimates, unknown currencies with `USD`, or unverified supplier matches with confirmed entities.
- Structured logging with correlation IDs across requests and workflows; no silent exception swallowing; no `print()` / `console.log()` in production paths.
- Explicit configuration validation at startup (fail fast on missing/invalid required env vars). No committed secrets.
- Every external call (including LLM calls) must have bounded timeouts, retry limits, and structured error handling.
- Formatting/linting: Ruff (Python), ESLint + Prettier (TypeScript).

### Architecture Patterns
- **Repository structure:**
  ```text
  tradeshock/
  ├── apps/
  │   ├── api/
  │   └── web/
  ├── packages/
  │   ├── domain/
  │   ├── database/
  │   ├── contracts/
  │   └── agent-runtime/
  ├── ml/
  │   ├── datasets/
  │   ├── features/
  │   ├── training/
  │   └── evaluation/
  ├── infrastructure/
  │   ├── docker/
  │   └── scripts/
  ├── docs/
  │   ├── architecture/
  │   ├── decisions/
  │   └── security/
  ├── scripts/
  ├── tests/
  ├── openspec/
  ├── pyproject.toml
  ├── pnpm-workspace.yaml
  └── README.md
  ```
- **Local Docker strategy (resource constraints win):** Default local workflow runs API, web, and worker as host processes with PostgreSQL 16 (`pgvector/pgvector:pg16`) in a single Docker container. Individual Docker containers are controlled by scripts:
  `./scripts/start-db.sh`, `./scripts/stop-db.sh`, `./scripts/start-api.sh`, `./scripts/stop-api.sh`, `./scripts/start-worker.sh`, `./scripts/stop-worker.sh`, `./scripts/status.sh`, `./scripts/reset-dev.sh`.
  Dependencies may run natively or remotely when the host cannot run multiple containers concurrently. Production and CI may run concurrent containers where resources permit.
- **Database design:** PostgreSQL schema boundaries planned across `identity`, `business`, `sources`, `events`, `context`, `investigations`, `evidence`, `analytics`, `ml`, `scenarios`, `policies`, `actions`, `audit`, `observability`. Use UUID identifiers, explicit `tenant_id` columns, foreign keys for core relationships (JSONB only for source-specific payloads), reversible Alembic migrations where practical, and unique idempotency constraints for state-changing operations.
- **Authentication & authorization:** Replaceable identity-provider abstraction. MVP uses email/password with Argon2id password hashing, secure session management, short-lived access credentials where applicable, tenant isolation, and role-based access control (RBAC).
- **Agent runtime (LangGraph):** Explicit state transitions, conditional routing, human-in-the-loop interrupts for approvals, checkpointing interface, and bounded execution. LLM calls go through a provider-agnostic interface enforcing timeouts, token budgets, retry limits, structured output validation, usage/cost tracking, and provider-level error handling. Deterministic business workflows never require a paid LLM.
- **Approval-payload binding:** Consequential actions require human approval bound to a specific payload/hash; modifying the payload invalidates approval.
- **API contracts:** Versioned REST endpoints under `/api/v1/*`, documented with OpenAPI.

### Testing Strategy
- **Unit tests:** Business logic, deterministic calculations, schemas, policies.
- **Integration tests:** Database (including migrations from empty DB & tenant isolation), external HTTP integrations mocked via **Mockoon** (`mockoon-cli` with committed environment JSON files under `tests/fixtures/mockoon/`).
- **Contract tests:** API (OpenAPI) and event schemas.
- **Failure-injection tests:** Retries, duplicate delivery/idempotency, timeouts, crash/recovery.
- **E2E tests:** Critical business journeys with Playwright.
- **Frontend unit tests:** Vitest.
- **Backend tests:** pytest.
- **Coverage target:** **80% for core business logic** (not an arbitrary global percentage over generated code, UI boilerplate, or configuration).
- **ML discipline (later phases):** Temporal train/test separation, precision/recall/calibration metrics, and explicit labels distinguishing demonstration, research, experimentally validated, and production-approved models.

### Git Workflow
- **Trunk-based development** with short-lived feature branches (avoid long-lived development branches).
- **Conventional Commits** (e.g., `feat:`, `fix:`, `test:`, `docs:`, `refactor:`, `chore:`).
- **OpenSpec workflow:** Create and strictly validate change proposals (`openspec validate <id> --strict`) before implementing new capabilities, breaking changes, or architecture shifts. Archive completed changes in a separate PR after deployment.
- **Document architectural decisions** as ADRs in `docs/decisions/`.

## Domain Context
- **Initial domain model scope:** Supplier, Product, SKU, Purchase Order, Inventory Position, Shipment, External Event, Risk Assessment, Investigation, Recommendation, Approval, Execution, Verification.
- **Severity ≠ business impact:** Stored separately; a high-severity event may be irrelevant to a given tenant.
- **Provenance mandatory:** Source ID, URL/internal record ID, retrieval timestamp vs publication timestamp (kept distinct), content hash, extraction status, reliability classification, license/permitted-use.
- **Autonomy matrix:** Read/extract/calculate/recommend/draft = autonomous; send supplier comms / modify POs / change supplier records / financial commitments = human approval required; payments = out of scope.
- **Unit economics:** Track cost per investigation, cost per successful action, automation coverage, and net business value. Separate gross modeled exposure, potentially mitigated exposure, verified avoided cost, and actual operating expenditure.
- **MVP phasing:** Phase 0 (Foundation: `add-foundation-scaffold`) → Phase 1 (Business data) → Phase 2 (Event intelligence) → Phase 3 (Investigation & analytics) → Phase 4 (ML & prediction) → Phase 5 (Sandbox & execution) → Phase 6 (Continuous operations).

## Important Constraints
- **Explicit non-goals (v1):** Generic CRM/sales automation, voice AI, full ERP replacement, autonomous purchasing/payments/supplier switching, arbitrary user code execution, custom foundation model training, multi-agent swarm, Kafka, Kubernetes, dedicated graph DB, predictive geopolitical forecasting, SOC 2 certification, global real-time data coverage.
- **Security & governance:** Multi-tenant isolation from day one, least privilege, external content treated as untrusted (prompt-injection defense), no unrestricted shell access, no direct DB mutations by agents, external policy engine, complete audit trail.
- **Licensing / supply chain:** OSS-first; prefer MIT, Apache 2.0, BSD, PostgreSQL License. AGPL/GPL/source-available/commercial dependencies require explicit review. Track pinned versions and third-party licenses.
- **Operational targets (engineering acceptance targets, not SLAs):** Ingestion p95 < 5s after receipt; dashboard API p95 < 500ms for indexed queries; zero duplicate business actions from duplicate events/requests; zero unauthorized consequential writes; no silent loss of accepted events; resumable investigations across worker restarts.
- **Superseded PRD defaults (to record in ADRs during Phase 0):**
  - Docker Compose local dev ([prd.md](../prd.md) §16.2, §22) → superseded by single-container lifecycle scripts.
  - PydanticAI ([prd.md](../prd.md) §7.1, §22) → superseded by LangGraph + Pydantic v2.
  - Mandatory Phase 0 Temporal/MLflow/Evidently/Grafana deployments → deferred until first real use case.

## External Dependencies
No external runtime integrations are wired up yet. Planned boundaries:
- **PostgreSQL + `pgvector`:** Local container via `scripts/start-db.sh`, native install, or remote dev instance.
- **LLM & Embedding providers:** Configurable OpenAI-compatible HTTP endpoint (Ollama locally or hosted OpenAI-compatible provider). Optional for deterministic workflows.
- **Future/deferred services:** Temporal Server, MLflow, Evidently, SeaweedFS, Caddy, OpenTelemetry collector/Prometheus/Grafana/Loki, Sentry, external trade/news/ERP APIs.
