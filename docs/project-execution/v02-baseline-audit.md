# TradeShock v0.2 Baseline Audit

**Date:** 2026-12-24  
**Baseline commit:** `main` at `265ed7d` (merged audit + Control Tower UI + Groq fallback + Cycle 3 hardening)  
**Working branch:** `feat/v02-supply-chain-intelligence`

## 1. Reconciled History

| Branch / commit | Status on `main` | Notes |
| --- | --- | --- |
| `255135f` Initial v0.1.0 MVP | merged | Phase 0–12 scaffold, 12 OpenSpec specs, 8-screen UI |
| `04271f1` / `0c9cf0c` production-readiness audit | merged via `265ed7d` | Durable LangGraph checkpoints, fail-closed RLS policies, DB rate limiter, row locks, SSRF DNS validation, CSV formula-injection defenses, Argon2id timing |
| `6603545` Control Tower UI redesign + Groq fallback | merged via `265ed7d` | 8-screen dark/light Control Tower, `FallbackLLMProvider` (OpenRouter → Groq), zero frontend CVEs |
| `629bd91` Cycle 3 hardening | merged via `265ed7d` | API-wired checkpoint saver, DB rate limit across app restarts, transaction-local RLS tenant context (`set_config`), `0px` mobile overflow |

No validated security fix was lost. Postgres integration gates pass from migrations `0001` → `0005`.

## 2. Existing Capabilities (Verified)

- **Platform:** uv + pnpm monorepo, Python 3.12, FastAPI `/api/v1`, Next.js 15 App Router (strict TS, Zod v4), SQLAlchemy 2 async, Alembic, PostgreSQL 16 + pgvector.
- **Tenancy & auth:** Argon2id, SHA-256 opaque sessions, HMAC bearer tokens, RBAC (`owner/admin/analyst/viewer`), DB-backed auth rate limit, RLS policies on 10 tenant tables, transaction-local tenant GUC.
- **Supply chain domain:** supplier/site/product/material/SKU/PO/inventory/shipment CRUD, CSV/JSON supplier import with row-level errors and formula-injection neutralization, entity resolution, deterministic synthetic demo seed.
- **Lifecycle:** manual event ingest with fingerprint dedup + prompt-injection fencing; deterministic exposure mapping; bounded LangGraph investigation (precheck → synthesize, `MOCK_LLM`); citation verification; Decimal impact engine (`impact_v1.0.0`); best/base/worst duration scenarios; ranked mitigation options; payload-bound approvals with expiry + row locks; dry-run/controlled mock execution + hash verification; synthetic ML candidate registry; audit + usage records.

## 3. Gaps Against v0.2 Target

| Area | Gap | Severity |
| --- | --- | --- |
| External connectors | Only manual ingest + source registry metadata; no connector interface, fetch/normalize/dedup pipeline, source sync health, or failure persistence | P0 |
| Event normalization | No canonical normalized headline, source reliability, language, extraction metadata, related-event grouping | P1 |
| Business context | No customers, customer commitments, supplier contracts, warehouses; exposure result lacks persisted lineage detail | P0 |
| RAG / evidence | No tenant-scoped document store, chunking, retrieval, or document citations; all evidence is inline event text | P0 |
| Investigation runtime | Only 2 graph nodes; no persisted stage/heartbeat, no resume/reassess endpoint, no opt-in live LLM wiring | P0 |
| Proactive monitoring | No rules, alerts, deduplication/cooldown, acknowledgement, resolution, or notifications | P0 |
| ML predictions | Registry + synthetic experiment only; predictions are not persisted or exposed via inference | P1 |
| Reports | No report catalog, JSON/CSV export, or export audit | P1 |
| Frontend | 8 tab views (no URL routes); missing Monitoring, Reports, Settings, Business Exposure split, Suppliers surface | P0 |
| Documentation | No v0.2 architecture/security/operations/testing docs or local-run screenshots for new surfaces | P1 |

## 4. Security & Architecture Risks Identified

1. New tenant-owned tables must receive RLS policies and be included in the Postgres integration verification; otherwise leak surface grows.
2. Connector HTTP fetches are SSRF-prone: all endpoints must pass `validate_outbound_url` before request and on every redirect target; connector errors must be persisted, never panic the API.
3. Free-text documents and external feeds are untrusted: all retrieved excerpts must be sanitized/fenced before LLM use; citations must reference persisted chunk IDs.
4. Monitoring rules run on every ingest: evaluation must be bounded, deterministic, tenant-scoped, and deduplicated with cooldown windows to prevent alert storms.
5. ML remains `synthetic_validation_only`; predictions must carry model version, horizon, features, limitations and can never execute actions.
6. Report exports must be tenant-scoped and audit-logged; CSV output must neutralize formula-leading cells.

## 5. Reusable Components

- `tradeshock_domain`: `Decimal` impact engine, exposure mapper, policy evaluator, approval binding, recommendation ranking, SSRF/prompt-injection guards.
- `tradeshock_agent_runtime`: provider abstraction, fallback chain, `PostgresCheckpointSaver`, citation verifier.
- `tradeshock_database`: tenant-scoped repository base, RLS migration pattern, rate limiter.
- Web: `WorkspaceShell`, Primitives, Zod API client.

## 6. Implementation Sequence

1. Migration `0006` + ORM models (context entities, connector runs, documents/chunks, monitoring, ML predictions, investigation progress) with RLS.
2. Connector framework + event normalization/dedup + source sync API.
3. Business context APIs + tenant-scoped document RAG + exposure explainability.
4. Expanded bounded investigation graph with persisted stages, reassessment, opt-in live LLM.
5. Monitoring engine (rules, alerts, notifications) wired into ingest/reassessment.
6. Persisted ML predictions and report generation/export.
7. Frontend: 12 routed surfaces + API client wiring.
8. Tests (unit, real PG integration, adversarial), docs, OpenSpec changes, live E2E screenshots.

## 7. Migration Risks

- `0006` must upgrade cleanly from an existing `0005` database and downgrade to `0005`; tested on real PostgreSQL 16 (`pgvector/pgvector:pg16`).
- SQLite unit DB relies on `schema_translate_map`; all new models/schemas must be added to the test harness.
- Existing API response contracts remain backward-compatible; new fields are optional/defaulted.
