# TradeShock v0.2 Verification Report

All figures below are from commands actually executed on this branch.

## Backend gates
| Gate | Command | Result |
|---|---|---|
| Ruff lint | `ruff check packages apps tests` | pass |
| Ruff format | `ruff format --check packages apps tests` | pass (74 files) |
| mypy strict | `mypy packages apps/api/src` | pass (64 files) |
| Unit tests | `pytest tests/unit -q` | **50 passed** (36 pre-existing + 14 new v0.2 domain/API tests) |
| Full suite + coverage | `pytest --cov -q` (PG16) | **64 passed; coverage 89.97%** (gate 80%) — `core = "sysmon"` pinned in coverage config: the C tracer drops async DB endpoint bodies after aiosqlite thread switches (verified empirically; sysmon traces correctly) |
| PG integration | `TEST_POSTGRES_URL=... pytest tests/integration/test_v02_postgres.py` | **1 passed** — pgvector rows 384-dim `hash-bow-v1` persisted; checkpoint resume `resumed_from_checkpoint=true` |
| PG adversarial | `pytest tests/adversarial -q` (PG16) | **11 passed** |
| Migrations | alembic upgrade head on PG16 (`0006`) | pass (roundtrip verified at M1) |

## Frontend gates
| Gate | Result |
|---|---|
| `pnpm format:check` | pass |
| `pnpm lint:web` (eslint --max-warnings=0) | pass |
| `pnpm typecheck:web` | pass |
| `pnpm test:web` (vitest) | **2 passed** |
| `pnpm build:web` | pass — all 12 routes prerendered |
| Playwright E2E | **2 passed** (shell render; all 12 routes routed) |

## Live demo evidence
- Real API (uvicorn) + PostgreSQL 16 (`pgvector/pgvector:pg16` @5439) +
  production web build: tenant seeded, source synced, investigation run,
  ML promoted + prediction created, monitoring evaluated (2 alerts,
  2 in-app notifications), audit trail populated.
- 24 screenshots (12 desktop 1440×900 + 12 mobile 390×844) in
  `docs/assets/screenshots/v02/`; measured mobile horizontal overflow **0px**
  on every route.
- OpenSpec: `openspec validate add-v02-intelligence-platform --strict` → valid.

## Capability classification (honest)
| Capability | Class |
|---|---|
| Connectors (RSS/JSON/GDELT/synthetic), SSRF fetch, runs/health, dedup, related events | **Implemented & verified** (unit + API tests) |
| Business context APIs + exposure overview/explain lineage | **Implemented & verified** |
| Tenant RAG over pgvector (`hash-bow-v1`) | **Implemented & verified on PG16**; embeddings are deterministic hashing, not neural semantics |
| Staged bounded investigation + reassess/resume | **Implemented & verified on PG16** |
| Opt-in live LLM | **Implemented, not exercised live** (no provider call made; fallback path unit-reasoned; default off) |
| Proactive monitoring (rules/alerts/notifications/dedup/cooldown) | **Implemented & verified**; email delivery **simulated** as recorded `skipped` |
| ML predictions | **Implemented & verified** on synthetic model; accuracy **simulated** (`synthetic_validation_only`) |
| Reports JSON/CSV with audit | **Implemented & verified** (CSV formula test) |
| 12-surface frontend | **Implemented & verified** (build, unit, E2E, screenshots) |
| Scheduled monitoring ticker | **Partial** — evaluation endpoint exists; external cron/worker wiring documented, not bundled |
| Real-world connector feeds | **Partial** — parsers/handlers verified with fixtures/mocks; no production feed credentials exercised |

## Known limitations
- GDELT records carry headline only (API provides no body); RSS/JSON carry full text.
- `hash-bow-v1` retrieval is lexical-overlap hashing, not semantic embeddings.
- Live-LLM path requires operator-provided keys; verified by design + fallback tests only.
- Email notifications are recorded-not-sent until an SMTP/provider integration lands.
