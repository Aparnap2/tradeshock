<div align="center">

# TradeShock

**From external signals to verified business action.**

An open-source, self-hostable, event-driven B2B decision intelligence platform that monitors supply-chain disruptions, maps exposure to real business context, investigates with bounded evidence-backed workflows, calculates financial impact deterministically, recommends mitigations, enforces human approval, and verifies outcomes.

[![Release](https://img.shields.io/badge/version-0.2.0-0f4c81?style=flat-square)](docs/RELEASE_NOTES.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-0f6838?style=flat-square)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/python-3.12+-3776ab?style=flat-square&logo=python&logoColor=white)](pyproject.toml)
[![Next.js 15](https://img.shields.io/badge/next.js-15-000000?style=flat-square&logo=next.js&logoColor=white)](apps/web/package.json)
[![PostgreSQL 16 + pgvector](https://img.shields.io/badge/postgresql-16%20%2B%20pgvector-336791?style=flat-square&logo=postgresql&logoColor=white)](infrastructure/scripts/common.sh)
[![LangGraph](https://img.shields.io/badge/orchestration-LangGraph-1c3c3c?style=flat-square)](packages/agent-runtime)
[![OpenSpec](https://img.shields.io/badge/specs-12%2F12%20strict%20valid-0f6838?style=flat-square)](openspec/specs/)

[Quick Start](#quick-start-local-low-ram) · [Live Demo](#see-it-in-action) · [Architecture](#architecture) · [Why TradeShock](#why-tradeshock) · [Verification](#verification--quality-gates) · [Roadmap](#roadmap--deferred-infrastructure)

</div>

---

## See It in Action

*Real end-to-end Playwright recording against live PostgreSQL 16 (`pgvector/pgvector:pg16`), FastAPI, and Next.js 15 production build — using clearly labelled synthetic supply-chain fixtures and deterministic mock LLM mode.*

<p align="center">
  <img src="docs/assets/e2e-demo.gif" alt="TradeShock E2E Demo: sign in, seed synthetic dataset, ingest disruption event, run LangGraph investigation, inspect audit trail" width="100%" />
</p>

<p align="center">
  <a href="docs/assets/e2e-demo.webm">Download full WebM recording</a>
</p>

---

## Screenshots

*Dark-theme **Control Tower** workspace redesigned around `Signal → Context → Investigation → Impact → Decision → Execution → Verification`.*

| 1. Live Readiness & Tenant Sign-In | 2. Command Center (Persisted Counts) |
| --- | --- |
| ![Sign-in and live API readiness](docs/assets/01-signin-and-readiness.png) | ![Command Center seeded with synthetic suppliers and disruption event](docs/assets/02-command-center-seeded.png) |

| 3. Investigation Workspace & Conflict Preservation | 4. Deterministic Scenario Intelligence |
| --- | --- |
| ![LangGraph investigation with preserved evidence conflicts](docs/assets/03-investigation-evidence.png) | ![Best/base/worst deterministic Decimal scenario comparison](docs/assets/04-scenarios.png) |

| 5. Decisions, Payload-Bound Approvals & Dry-Run Verification | 6. Agent Operations & Scoped ML Registry |
| --- | --- |
| ![Decisions and approvals with SHA-256 payload hash](docs/assets/04-decisions-approvals.png) | ![Agent Operations telemetry and synthetic ML registry](docs/assets/07-agent-operations.png) |

| 7. Correlation-ID Audit & Governance Explorer | 8. Responsive Mobile View (`390×844`) |
| --- | --- |
| ![Audit trail showing event ingestion and workflow actions](docs/assets/04-audit-trail.png) | ![Responsive mobile Command Center layout](docs/assets/05-mobile-command-center.png) |

---

## Why TradeShock?

Most supply-chain tools stop at alerts or dashboards. TradeShock closes the full operational loop without letting an LLM become the system of record:

| Concern | Generic AI Wrapper / Alert Tool | TradeShock |
| --- | --- | --- |
| **Impact Math** | LLM guesses numbers | **100% deterministic Python `Decimal`** (`impact_v1.0.0`) with explicit missing-data flags |
| **Evidence & Citations** | Free-form prose | **Citation verifier** rejects fabricated IDs; conflicting reports are preserved side-by-side |
| **External Content Safety** | Raw text fed to prompts | **Prompt-injection sanitizer + fencing** and **SSRF URL validator** |
| **Consequential Actions** | Unbounded agent tool calls | **External policy engine** + **SHA-256 payload-bound human approval**; payments/autonomous buying hard-blocked |
| **Vendor Lock-In** | Mandatory paid LLM & IdP | **Provider-agnostic** (Ollama / OpenAI-compatible / deterministic mock) + **replaceable auth** (Argon2id MVP) |
| **Local Resource Footprint** | Heavy Compose/K8s stack | **Host API/web/worker + single `pgvector/pgvector:pg16` container** |

---

## Architecture

### Core Decision Lifecycle

```mermaid
flowchart LR
    E["External Event"] --> S["SSRF & Injection Guard"]
    S --> X["Exposure Mapping"]
    X --> I["Bounded LangGraph Investigation"]
    I --> V["Evidence & Conflict Check"]
    V --> C["Deterministic Decimal Impact"]
    C --> R["Ranked Mitigations"]
    R --> A["SHA-256 Human Approval"]
    A --> EX["Idempotent Dry-Run Execution"]
    EX --> VF["Independent Verification & Audit"]
```

### Modular Monolith Boundaries

```mermaid
flowchart TD
    Web["apps/web (Next.js 15 + TS strict + Zod)"] -->|Typed REST / Cookies| API["apps/api (FastAPI /api/v1)"]
    API --> Contracts["packages/contracts (Pydantic v2)"]
    API --> Domain["packages/domain (Pure Python, 0 framework deps)"]
    API --> DB["packages/database (SQLAlchemy 2 + Alembic)"]
    API --> RT["packages/agent-runtime (LangGraph + LLM Port)"]
    DB --> PG[("PostgreSQL 16 + pgvector (12 Schemas)")]
    RT -.->|OpenAI-compatible HTTP| LLM["Mock / Ollama / Hosted / Mockoon"]
    ML["ml/ (Time-aware baseline + LogReg)"] --> API
```

- **PostgreSQL 16 schemas:** `identity`, `audit`, `observability`, `business`, `sources`, `events`, `investigations`, `evidence`, `scenarios`, `recommendations`, `actions`, `ml` (all created via 3 reversible Alembic migrations: `0001` → `0002` → `0003`).
- **Five governing principles:** Context before intelligence · Evidence before conclusions · Deterministic calculations before LLM numbers · Autonomy within boundaries · Recovery before perfection.

---

## What's New in v0.2 — Supply Chain Decision Intelligence

_Twelve routed surfaces, live screenshots (desktop + mobile) captured against the real API + PostgreSQL 16 stack with a seeded synthetic tenant._

| Command Center | Global Intelligence | Investigations | Business Exposure |
| --- | --- | --- | --- |
| ![Command Center](docs/assets/screenshots/v02/desktop/command-center.png) | ![Global Intelligence](docs/assets/screenshots/v02/desktop/global-intelligence.png) | ![Investigations](docs/assets/screenshots/v02/desktop/investigations.png) | ![Business Exposure](docs/assets/screenshots/v02/desktop/business-exposure.png) |

| Suppliers | Scenarios & Forecasts | Decision Workspace | Monitoring & Alerts |
| --- | --- | --- | --- |
| ![Suppliers](docs/assets/screenshots/v02/desktop/suppliers.png) | ![Scenarios](docs/assets/screenshots/v02/desktop/scenarios.png) | ![Decisions](docs/assets/screenshots/v02/desktop/decisions.png) | ![Monitoring](docs/assets/screenshots/v02/desktop/monitoring.png) |

| Reports | Models & Evaluation | Audit & Governance | Settings (Connectors + RAG) |
| --- | --- | --- | --- |
| ![Reports](docs/assets/screenshots/v02/desktop/reports.png) | ![Models](docs/assets/screenshots/v02/desktop/models.png) | ![Audit](docs/assets/screenshots/v02/desktop/audit.png) | ![Settings](docs/assets/screenshots/v02/desktop/settings.png) |

Mobile captures (390×844, 0px horizontal overflow measured on all routes): `docs/assets/screenshots/v02/mobile/`.

**v0.2 capabilities:** connector framework (RSS/JSON/GDELT/synthetic) with SSRF-guarded fetching and persisted runs · business-context engine (customers, commitments, contracts, warehouses) with exposure explanation lineage · tenant RAG over pgvector (deterministic `hash-bow-v1` embeddings) · 6-stage bounded investigation graph with durable checkpoint resume and reassessment · opt-in live LLM with citation-verified deterministic fallback (default off) · proactive monitoring with dedup/cooldown alerts · persisted ML predictions (`synthetic_validation_only`) · 8 governed reports with audited, formula-safe CSV. Details: `docs/architecture/*-v02*`, `docs/project-execution/v02-verification-report.md`.

## Key Capabilities (v0.1.0)

- **Supply-Chain Domain & Import (`business`)** — Suppliers, sites, products, SKUs, materials, POs, inventory positions, shipments, CSV/JSON import with per-row error reports, exact/normalized/fuzzy deduplication, deterministic quality scoring, version history, and clearly labelled synthetic seed datasets.
- **Event Intelligence (`sources`, `events`)** — 6-category taxonomy (`geopolitical`, `weather`, `logistics`, `regulatory`, `financial`, `operational`), distinct `published_at` vs `retrieved_at`, content-hash deduplication, prompt-injection detection/fencing, and SSRF validation.
- **Exposure & Impact Engine (`impact_v1.0.0`)** — Direct/indirect supplier, SKU, PO, and shipment exposure mapping with explicit missing-dependency gaps; currency-safe `Decimal` coverage days, stockout windows, revenue/margin exposure, and best/base/worst scenario comparison.
- **Bounded LangGraph Investigations (`investigations`, `evidence`)** — Deterministic pre-checks before LLM calls, deterministic mock-LLM mode (zero paid API key needed), citation verification rejecting fabricated evidence IDs, conflict preservation, token/step budgets, and checkpoint/resume interrupts.
- **Governed Execution (`recommendations`, `actions`)** — Transparent ranked mitigation options with trade-offs & lineage, external policy engine hard-blocking `execute_payment` / `autonomous_purchase` / `autonomous_supplier_switch`, SHA-256 payload-bound approval with expiry, idempotent dry-run dispatch, independent verification, and full audit trail.
- **Honest Scoped ML (`ml/`)** — Pure-Python time-aware train/val/test split, statistical baseline + L2 logistic regression, drift delta, candidate-only registry with explicit human promotion gate. Strictly labelled **`synthetic_validation_only`**.
- **Enterprise-Ready Hygiene** — Argon2id password hashing, SHA-256 hashed opaque sessions, short-lived HMAC bearer tokens, RBAC (`owner`/`admin`/`analyst`/`viewer`), correlation-ID structured JSON logging with secret scrubbing, OpenTelemetry API interface, and backup/restore scripts.

---

## Quick Start (Local, Low-RAM)

**Prerequisites:** Python 3.12+ (`uv`), Node.js 22+ (`pnpm`), Docker (optional — native/remote PostgreSQL works via `DATABASE_URL`), `mockoon-cli` (for HTTP integration tests).

```bash
# 1. Clone & configure
git clone https://github.com/Aparnap2/tradeshock.git
cd tradeshock
cp .env.example .env

# 2. Start single PostgreSQL 16 + pgvector container
./scripts/start-db.sh
./scripts/status.sh

# 3. Install workspace dependencies
uv sync
pnpm install

# 4. Run reversible migrations (creates all 12 schemas + pgvector)
uv run alembic -c packages/database/alembic.ini upgrade head

# 5. Start API on host (terminal 1)
uv run uvicorn tradeshock_api.main:app --reload --host 127.0.0.1 --port 8000

# 6. Start web workspace on host (terminal 2)
pnpm dev:web
```

Open **`http://127.0.0.1:3000`** (API docs at **`http://127.0.0.1:8000/docs`**).

### Lifecycle & Backup Scripts
```bash
./scripts/start-db.sh       # Start pgvector/pgvector:pg16 container
./scripts/stop-db.sh        # Stop container (preserves volume)
./scripts/backup-db.sh      # Compressed pg_dump backup
./scripts/restore-db.sh F   # Restore from backup archive
./scripts/start-api.sh      # Optional non-root API container
./scripts/start-worker.sh   # Optional non-root worker container
./scripts/status.sh         # Inspect container & DB status
./scripts/reset-dev.sh      # Wipe local dev state (confirmation required)
```

---

## Verification & Quality Gates

```bash
# Backend checks
uv run ruff check packages apps/api/src ml tests
uv run mypy packages apps/api/src ml
uv run pytest --cov

# Integration (live Mockoon CLI + PostgreSQL 16 Alembic roundtrip)
TEST_POSTGRES_URL="postgresql+psycopg://tradeshock:tradeshock_dev@127.0.0.1:5432/tradeshock" \
  uv run pytest tests/integration/test_mockoon_and_migrations.py -v

# Frontend checks
pnpm format:check && pnpm lint:web && pnpm typecheck:web && pnpm test:web && pnpm build:web

# OpenSpec strict validation
openspec validate --strict --all
```

Actual verified results are maintained continuously in [docs/project-execution/verification-report.md](docs/project-execution/verification-report.md).

---

## Roadmap & Deferred Infrastructure

**Intentionally deferred until justified by real operational demand:** Temporal Server, MLflow, Evidently, Grafana/Loki, Sentry, SeaweedFS, Caddy, Kafka, Valkey, gVisor/Firecracker, and Kubernetes.

- **Current release:** `v0.1.0` — Complete Phase 0–12 vertical lifecycle with deterministic mock LLM & labelled synthetic dataset (`synthetic_validation_only` for ML).
- **Next milestones:** Connect licensed live trade/port event feeds, validate ML on real historical delivery datasets, integrate customer ERP/CSV mappings, and harden multi-node deployment.
- Full delivery tracker: [docs/project-execution/master-checklist.md](docs/project-execution/master-checklist.md)
- Decisions (ADRs): [docs/decisions/](docs/decisions/)
- Threat model & security: [SECURITY.md](SECURITY.md) · [docs/security/threat-model.md](docs/security/threat-model.md)
- Operations runbook: [docs/operations/runbook.md](docs/operations/runbook.md)
- Known limitations: [docs/project-execution/known-limitations.md](docs/project-execution/known-limitations.md)

---

## Contributing & License

Contributions are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).  
Licensed under the **MIT License** ([LICENSE](LICENSE)).
