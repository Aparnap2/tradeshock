<div align="center">

# TradeShock

**Open-source product direction — Supplier Disruption Response System**

A focused system for small and midsize US importers and distributors that monitors supplier disruptions, connects them to internal business context, calculates operational and financial exposure deterministically, prepares evidence-backed mitigation decisions, enforces human approval, and verifies executed actions.

> **MVP outcome:** Identify a supplier disruption, calculate its operational consequences, and prepare a verified mitigation decision before it becomes a stockout.

[![Release Candidate](https://img.shields.io/badge/version-v0.3--rc-0f4c81?style=flat-square)](docs/project-execution/v03-release-qualification-report.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-0f6838?style=flat-square)](LICENSE)
[![Tests](https://img.shields.io/badge/tests-125%20passed%20%7C%2090.67%25%20cov-0f6838?style=flat-square)](docs/project-execution/v03-release-qualification-report.md)
[![Type Safety](https://img.shields.io/badge/mypy-73%20files%20clean-3776ab?style=flat-square)](pyproject.toml)
[![OpenSpec](https://img.shields.io/badge/OpenSpec-15%2F15%20strict%20valid-0f6838?style=flat-square)](openspec/)
[![Prod CVEs](https://img.shields.io/badge/pip--audit%20%26%20pnpm%20audit-0%20vulns-0f6838?style=flat-square)](docs/project-execution/v03-hardening-evidence.json)

[Product Definition](#-product-definition) · [Live Walkthrough](#-see-it-in-action) · [Five Capabilities](#-what-this-demonstrates) · [Architecture](#-architecture) · [Case Study](docs/CASE_STUDY.md) · [Quick Start](#-quick-start-local-low-ram) · [Hire / Custom Build](docs/COMMERCIAL.md)

</div>

> **Status:** **Verified development release candidate (`v0.3-rc`)** on `feat/v03-real-world-intelligence`. External feeds (`gcaptain.com`, `feeds.bbci.co.uk`, `data.gdeltproject.org`), local semantic embeddings (`BAAI/bge-small-en-v1.5`), live grounded LLM synthesis, PostgreSQL 16 + RLS, and persistent HTTP receiver read-back are exercised for real. Internal suppliers/POs/contracts are explicitly labelled **`synthetic_validation_only`** fixtures — no real supplier is ever contacted.

---

## Product Definition

TradeShock is a focused **Supplier Disruption Response System** for US small and midsize importers and distributors — not a generic supply-chain dashboard, an autonomous agent framework, or an enterprise architecture experiment. Core promise: *Know what changed, what it affects, what it might cost, and what to do next.*

MVP scope is frozen in [`docs/project-execution/supplier-disruption-mvp-checklist.md`](docs/project-execution/supplier-disruption-mvp-checklist.md). Explicit non-goals include general-purpose business assistants, generic CRM integrations, autonomous purchasing/payments, full ERP, general geopolitical dashboards, multi-agent swarms, Kubernetes/microservices, a generic workflow builder, and a full digital-twin platform.

Six capabilities:

1. **Monitor** — geopolitical developments, trade restrictions, maritime disruptions, weather events, supplier-related news (event-driven ingestion).
2. **Understand exposure** — connect events to suppliers, purchase orders, products, warehouses, contracts, dependencies (contextual data intelligence).
3. **Investigate** — RAG, bounded agentic reasoning, external sources (agentic AI + persistent workflows).
4. **Predict** — disruption probability, financial exposure, potential delays, alternative scenarios (scoped ML pipeline).
5. **Recommend and respond** — mitigation options, cost comparison, request approval, execute permitted actions (human-in-the-loop).
6. **Learn and improve** — track outcomes, prediction quality, false alerts, investigation effectiveness (feedback and evaluation).

### Architecture Scope (keep / drop)

Keep: PostgreSQL + pgvector (one primary data platform), LangGraph (persistent, bounded investigations), a scikit-learn ML pipeline (reproducible training), a scoped Docker sandbox (CSV/XLSX/document parsing, untrusted external file processing, feature extraction, ML training/evaluation, reproducible scenario sims), RAG (real embeddings, citations, provenance), a PostgreSQL-backed event scheduler, and outbox/retries.

Drop for this stage: Kubernetes, microservices (keep a modular monolith), Redis/Kafka (only when measured load justifies), dedicated MLflow infrastructure (start with filesystem/object-storage artifacts and DB metadata).

---

## See It in Action

*Recorded end-to-end against live PostgreSQL 16 (`pgvector/pgvector:pg16`), local `BAAI/bge-small-en-v1.5` embeddings, **`LIVE_LLM`** grounded synthesis, a persistent controlled HTTP receiver, and Next.js 15 production build.*

<p align="center">
  <img src="docs/assets/v03-demo.gif" alt="TradeShock v0.3 Control Tower E2E walkthrough: Command Center with priority signal, corroborated dual-source event drawer, 6-stage LIVE_LLM investigation with pgvector playbook retrieval, deterministic scenarios, verified HTTP receiver receipt, and correlation-linked audit trail" width="100%" />
</p>

<p align="center">
  <a href="docs/assets/v03-demo.webm">Download full v0.3 WebM</a> ·
  <a href="docs/assets/v02-demo.gif">Multi-route v0.2 GIF</a> ·
  <a href="docs/DEMO_GUIDE.md">3–5 Minute Demo Script</a>
</p>

| Command Center (Priority Signal + Live Health) | Cross-Source Corroboration (`reuters.com` + `apnews.com`) |
| --- | --- |
| ![Command Center](docs/assets/screenshots/v03/command-center.png) | ![Corroborated Event Drawer](docs/assets/screenshots/v03/intelligence-corroborated.png) |

| 6-Stage `LIVE_LLM` Investigation + pgvector SOP | Deterministic Scenarios (`impact_v1.0.0`) |
| --- | --- |
| ![Investigation Workspace](docs/assets/screenshots/v03/investigations.png) | ![Scenario Intelligence](docs/assets/screenshots/v03/scenarios.png) |

| Decisions & Verified HTTP Receiver Receipt | Correlation-Linked Audit Trail (9 Events) |
| --- | --- |
| ![Decisions and Verified Dispatch](docs/assets/screenshots/v03/decisions-verified.png) | ![Audit Trail](docs/assets/screenshots/v03/audit.png) |

| Mobile Command Center (`390×844`, `0px` overflow) | Full 12-Route v0.2 Gallery |
| --- | --- |
| ![Mobile Command Center](docs/assets/screenshots/v03/mobile-command-center.png) | Browse [`docs/assets/screenshots/v02/desktop/`](docs/assets/screenshots/v02/desktop/) & [`mobile/`](docs/assets/screenshots/v02/mobile/) |

---

## Supplier Disruption Response MVP — Demo Evidence

The Supplier Disruption Response MVP (deterministic procurement sandbox, stockout prediction surface, deterministic scenario suite, qualification metrics, and demo walkthrough) has a fresh control-tower recording, regenerated on 2026-12-25 with the current UI. All demo data is synthetic; no real supplier communication or real-world accuracy is claimed.

| Step | Evidence |
| --- | --- |
| Sign-in / readiness | [`docs/assets/01-signin-and-readiness.png`](docs/assets/01-signin-and-readiness.png) |
| Seeded command center + synthetic disruption ingest | [`docs/assets/02-command-center-seeded.png`](docs/assets/02-command-center-seeded.png) |
| Investigation with preserved conflicts | [`docs/assets/03-investigation-evidence.png`](docs/assets/03-investigation-evidence.png) |
| Scenario comparison + procurement sandbox outputs | [`docs/assets/04-scenarios.png`](docs/assets/04-scenarios.png) |
| Decisions → approve → dry-run → verified | [`docs/assets/04-decisions-approvals.png`](docs/assets/04-decisions-approvals.png) |
| Agent operations (LangGraph runs) | [`docs/assets/07-agent-operations.png`](docs/assets/07-agent-operations.png) |
| Audit & governance explorer | [`docs/assets/04-audit-trail.png`](docs/assets/04-audit-trail.png) |
| Responsive viewports (1280×720, 768×1024, 390×844) | [`docs/assets/08-laptop-command-center.png`](docs/assets/08-laptop-command-center.png) · [`docs/assets/06-tablet-command-center.png`](docs/assets/06-tablet-command-center.png) · [`docs/assets/05-mobile-command-center.png`](docs/assets/05-mobile-command-center.png) |

*Full recording: [`docs/assets/e2e-demo.webm`](docs/assets/e2e-demo.webm).* Regenerate with `node scripts/capture-e2e-demo.mjs`. Demo walkthrough doc: [`docs/project-execution/supplier-disruption-mvp-demo.md`](docs/project-execution/supplier-disruption-mvp-demo.md).

---

## What This Demonstrates

This repository is not a chatbot wrapper. It is a reference architecture proving five production engineering disciplines working together:

| Capability | What TradeShock Proves | Key Modules / Evidence |
| --- | --- | --- |
| **Data Engineering** | Messy external feeds (GDELT bulk, RSS, JSON), normalization, prompt-injection fencing, cross-source corroboration by domain, reliability scoring, CSV import with formula neutralization | [`services_events.py`](apps/api/src/tradeshock_api/services_events.py) · [`services_connectors.py`](apps/api/src/tradeshock_api/services_connectors.py) · [`corroboration.py`](packages/domain/src/tradeshock_domain/corroboration.py) |
| **Intelligence Engineering** | Local semantic embeddings (`BAAI/bge-small-en-v1.5`, 384-dim pgvector) + hybrid lexical/vector RAG + deterministic Python `Decimal` math (`impact_v1.0.0`) + scoped ML (`synthetic_validation_only`) | [`embeddings.py`](packages/agent-runtime/src/tradeshock_agent_runtime/embeddings.py) · [`services_rag.py`](apps/api/src/tradeshock_api/services_rag.py) · [`impact.py`](packages/domain/src/tradeshock_domain/impact.py) |
| **Agentic Engineering** | Bounded 6-stage LangGraph workflow, durable PostgreSQL checkpointing, citation verification rejecting fabricated evidence IDs, OpenRouter → Groq fallback chain, opt-in live LLM | [`investigation_graph.py`](packages/agent-runtime/src/tradeshock_agent_runtime/investigation_graph.py) · [`postgres_checkpointer.py`](packages/agent-runtime/src/tradeshock_agent_runtime/postgres_checkpointer.py) · [`fallback.py`](packages/agent-runtime/src/tradeshock_agent_runtime/fallback.py) |
| **Systems Engineering** | `FOR UPDATE SKIP LOCKED` scheduled polling + crash recovery, DB-backed rate limiting, fail-closed PostgreSQL RLS under non-owner role, NAT64-safe SSRF guard, idempotent HTTP outbox + independent read-back | [`poll_sources.py`](apps/api/src/tradeshock_api/poll_sources.py) · [`services_dispatch.py`](apps/api/src/tradeshock_api/services_dispatch.py) · [`security.py`](packages/domain/src/tradeshock_domain/security.py) · [`action_receiver.py`](apps/api/src/tradeshock_api/action_receiver.py) |
| **Delivery Engineering** | Strict Python (`ruff`, `mypy`) & TypeScript (`eslint`, `tsc`, `zod v4`), 15/15 OpenSpec validations, reversible Alembic `0001`→`0007`, backup/restore drill, live Playwright proof | [`v03-release-qualification-report.md`](docs/project-execution/v03-release-qualification-report.md) · [`drill-backup-restore.sh`](scripts/drill-backup-restore.sh) |

---

## Architecture

### Core Decision Lifecycle

```mermaid
flowchart LR
    E["External Feed<br/>(GDELT / RSS / JSON)"] --> S["NAT64-Safe SSRF &<br/>Injection Guard"]
    S --> C["Cross-Source<br/>Corroboration"]
    C --> X["Exposure Mapping &<br/>Semantic RAG"]
    X --> I["6-Stage LangGraph<br/>Investigation"]
    I --> V["Citation Verifier &<br/>Conflict Preservation"]
    V --> M["Deterministic Decimal<br/>Impact & Scenarios"]
    M --> A["SHA-256 Payload-Bound<br/>Human Approval"]
    A --> EX["Idempotent HTTP<br/>Dispatch Outbox"]
    EX --> VF["Independent Read-Back<br/>Verification & Audit"]
```

### Modular Monolith Boundaries

```mermaid
flowchart TD
    Web["apps/web (Next.js 15 + Strict TS + Zod v4)"] -->|Typed REST / HttpOnly Cookies| API["apps/api (FastAPI /api/v1)"]
    Worker["poll_sources.py (FOR UPDATE SKIP LOCKED)"] --> API
    API --> Contracts["packages/contracts (Pydantic v2)"]
    API --> Domain["packages/domain (Pure Python, 0 framework deps)"]
    API --> DB["packages/database (SQLAlchemy 2 + Alembic 0001-0007)"]
    API --> RT["packages/agent-runtime (LangGraph + Embeddings + Fallback)"]
    DB --> PG[("PostgreSQL 16 + pgvector (13 Schemas, RLS)")]
    RT -.->|OpenAI-compatible| LLM["Mock / Ollama / OpenRouter -> Groq"]
    API -.->|Idempotency-Key + Read-Back| RX["action_receiver.py (Controlled SQLite Receiver)"]
```

- **PostgreSQL 16 schemas (13):** `identity`, `audit`, `observability`, `business`, `sources`, `events`, `investigations`, `evidence`, `scenarios`, `recommendations`, `actions`, `ml`, `monitoring`.
- **Governing rule:** The LLM never computes authoritative financial numbers, never bypasses approval policy, and never writes unverified citations as fact.

---

## Verified Release Qualification Snapshot (`v0.3-rc`)

Measured directly on this repository (details and raw JSON evidence in [`docs/project-execution/`](docs/project-execution/)):

- **`125 passed`** (`pytest --cov` with real PostgreSQL 16 + Mockoon CLI) · **`90.67%` total coverage**
- **`73 source files`** passing `mypy` strict · **`96 files`** passing `ruff format --check` & `ruff check`
- **`15 / 15`** passing `openspec validate --strict --all`
- **`0 known vulnerabilities`** in both `uvx pip-audit` and `pnpm audit --prod`
- **Real external feed → verified action proof:** live `gcaptain.com/feed/` article (`is_synthetic=false`) → `BAAI/bge-small-en-v1.5` retrieval → `LIVE_LLM` synthesis (`369` tokens, `failure_reason=null`) → approval → persistent HTTP receiver read-back (`readback_http=200`, `payload_hash_match=true`) — [`v03-release-qual-evidence.json`](docs/project-execution/v03-release-qual-evidence.json)
- **Bandit scan (16,362 LOC):** `0 High / 1 Medium / 1 Low` (`B314` on `ET.fromstring`, mitigated by DTD/entity rejection; `defusedxml` follow-up)
- **Backup → restore drill:** `44` tables / `7` tenants / `5` events restored cleanly to scratch DB at `0007_v03_real_world_engine`; corrupted archive rejected non-zero.

**Honest limitations (not claimed complete):** `trivy`/`semgrep`/`gitleaks` are not installed locally · 72-hour wall-clock soak test & disk-exhaustion simulation are deferred · internal suppliers/POs/contracts remain `synthetic_validation_only` · no hosted production deployment yet.

Read the full engineering breakdown in **[`docs/CASE_STUDY.md`](docs/CASE_STUDY.md)** — including the real bugs caught (RFC 6052 NAT64 DNS64 SSRF false positive, live LLM JSON schema prompt gap, concurrency races, and CVE remediation).

---

## Open-Source Showcase vs. Commercial Engagement

Nothing is artificially crippled in this repository. Commercial value comes from solving a client's specific operational reality end-to-end:

| Open-Source Showcase (MIT) | Commercial Engagement |
| --- | --- |
| Reference architecture & modular monolith | Architecture tailored to your systems & compliance needs |
| Generic supply-chain domain model | Client-specific domain, SKUs, contracts & ERPs |
| Synthetic datasets & public RSS/GDELT adapters | Real enterprise data pipelines & licensed feeds |
| Controlled HTTP test receiver | Production ERP / procurement / ticketing integrations |
| Local low-RAM quick-start & runbook | Cloud/VPC deployment, observability, SLAs & maintenance |
| Community / GitHub Issues | Dedicated delivery, pilot execution & ongoing engineering |

**Need a custom operational intelligence or decision-automation system built?** See **[`docs/COMMERCIAL.md`](docs/COMMERCIAL.md)** for the discovery → paid pilot → production delivery model.

---

## Quick Start (Local, Low-RAM)

**Prerequisites:** Python 3.12+ (`uv`), Node.js 22+ (`pnpm`), Docker (optional — native/remote PostgreSQL works via `DATABASE_URL`).

```bash
# 1. Clone & configure
git clone https://github.com/Aparnap2/tradeshock.git
cd tradeshock
cp .env.example .env

# 2. Start single PostgreSQL 16 + pgvector container (default port 5432; override DB_PORT)
./scripts/start-db.sh
./scripts/status.sh

# 3. Install dependencies & run reversible migrations (0001 -> 0007)
uv sync
pnpm install
uv run alembic -c packages/database/alembic.ini upgrade head

# 4. Start API (terminal 1) & Web Control Tower (terminal 2)
uv run uvicorn tradeshock_api.main:app --reload --host 127.0.0.1 --port 8000
pnpm dev:web

# Optional: run one scheduled polling + stale-recovery pass
uv run python -m tradeshock_api.poll_sources --once

# Optional: start controlled idempotent action receiver (no real supplier contacted)
uv run python -m tradeshock_api.action_receiver --port 8091
```

Open **`http://127.0.0.1:3000`** (OpenAPI docs at **`http://127.0.0.1:8000/docs`**).

### Verification Commands
```bash
uv run ruff format --check packages apps tests && uv run ruff check packages apps tests
uv run mypy packages apps/api/src
TEST_POSTGRES_URL="postgresql+psycopg://tradeshock:tradeshock_dev@127.0.0.1:5432/tradeshock" \
  uv run pytest --cov
pnpm format:check && pnpm lint:web && pnpm typecheck:web && pnpm test:web && pnpm build:web
openspec validate --strict --all
```

---

## Documentation Index

- **[Engineering Case Study](docs/CASE_STUDY.md)** — hard bugs caught, adversarial tests, and measured results
- **[3–5 Minute Demo Guide](docs/DEMO_GUIDE.md)** — product walkthrough & architecture deep-dive script
- **[Commercial Engagement](docs/COMMERCIAL.md)** — custom AI systems engineering, pilot model & roadmap
- **[v0.3 Release Qualification Report](docs/project-execution/v03-release-qualification-report.md)**
- **[v0.3 Verification Report](docs/project-execution/v03-verification-report.md)**
- **[Supplier Disruption MVP Demo](docs/project-execution/supplier-disruption-mvp-demo.md)** — reproducible synthetic demo walkthrough (screenshots + WebM under `docs/assets/`)
- **[Architecture Decisions (ADRs)](docs/decisions/)** · **[Threat Model & Security](SECURITY.md)** · **[Operations Runbook](docs/operations/runbook.md)**

---

## Contributing & License

Contributions are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).  
Licensed under the **MIT License** ([LICENSE](LICENSE)).
