# Production Qualification — Cycle 2 Report

> Executed on branch `audit/production-readiness-v0.1` (not merged to `main`). Focus: closing P1 gaps around durable LangGraph checkpointing, fail-closed PostgreSQL Row-Level Security (RLS), distributed DB-backed rate limiting, dependency/SAST scanning, concurrent load profiling, and live database restart recovery (RTO).

## New Hardening Delivered (Migration `0005_durable_rls_and_ratelimit`)
1. **Durable LangGraph Checkpointing (`PostgresCheckpointSaver`):**
   - Added [postgres_checkpointer.py](../../packages/agent-runtime/src/tradeshock_agent_runtime/postgres_checkpointer.py) backed by `investigations.langgraph_checkpoints` and `investigations.langgraph_writes`.
   - Zero extra infrastructure required (uses existing PostgreSQL 16 + `psycopg` v3).
   - **Verified:** Graph instance #1 paused at human-approval `interrupt`, was deleted completely, and brand-new graph instance #2 resumed cleanly from PostgreSQL (`status == "approved"`).
2. **Fail-Closed PostgreSQL Row-Level Security (RLS):**
   - Enabled RLS + fail-closed `tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid` policies across 10 core tenant-owned tables (`business.{suppliers,purchase_orders,inventory_positions}`, `sources.event_sources`, `events.events`, `investigations.investigations`, `evidence.evidence_items`, `scenarios.scenario_runs`, `recommendations.recommendations`, `actions.action_requests`).
   - **Verified under non-owner role `tradeshock_rls_probe`:** Unset tenant returned **0 rows**; Tenant A saw strictly Tenant A; Tenant B saw strictly Tenant B.
3. **Distributed DB-Backed Rate Limiter:**
   - Added [rate_limit.py](../../packages/database/src/tradeshock_database/rate_limit.py) backed by `observability.rate_limit_buckets` with atomic `INSERT ... ON CONFLICT DO UPDATE`.
   - **Verified:** Counter persisted across separate DB sessions simulating multiple API replicas.

## Real Dependency & SAST Security Scans
| Scanner | Scope | Actual Result |
| --- | --- | --- |
| `pip-audit` (`uvx`) | Full Python workspace lock export | **`No known vulnerabilities found`** |
| `bandit -ll` (`uvx`) | `packages apps/api/src ml` | **Exit 0 (0 medium/high findings)** |
| `pnpm audit --prod` | Frontend production deps (`apps/web`) | **5 findings (2 moderate, 3 high)**: `postcss` transitive via `next` (patched `>=8.5.10/12/18/23`), `zod` `^3.24.0` (patched `>=4.6.6`, major bump) |
| Secret scan (`git grep`) | Tracked/staged files | **0 secret patterns found** |

## Real PostgreSQL 16 Load Profile & Recovery Time (RTO)
| Scenario | Sample / Setup | Measured Result |
| --- | --- | --- |
| Indexed `GET /api/v1/health/ready` | `n = 40` sequential | **`p50 = 1.87 ms`, `p95 = 2.18 ms`, `p99 = 2.49 ms`** |
| Mixed burst (`health/ready`, `suppliers`, `inventory`) | `n = 120` simultaneous (`pool=5/5`) | **`120/120 HTTP 200`**, `p50 = 604.27 ms`, `p95 = 657.26 ms`, `p99 = 666.06 ms` |
| Mixed burst comparison (`pool=15/15`) | `n = 120` simultaneous | `p50 = 682.32 ms`, `p95 = 707.18 ms`, `p99 = 719.68 ms` — **reverted to leaner `5/5`** (bottleneck is single-process event loop + `pool_pre_ping`, not pool size) |
| Live `docker restart tradeshock-db` | While API running | Saw `503` during restart → auto-recovered to `200 OK` in **`RTO = 0.64 s`**, all 3 seeded suppliers preserved |

## Honest Remaining Qualification Gaps
- **24–72 hour continuous soak test** & **disk exhaustion simulation** have not been executed locally.
- **External `postcss`/`zod` upgrades** (`pnpm audit --prod` 5 findings) remain queued as a dedicated frontend dependency upgrade PR (Zod 3→4 requires schema migration testing).
- **`trivy` / `semgrep` / `gitleaks`** container/secret scanners were not installed locally.
- **Real-world ML validation** requires historical customer delivery data; current ML remains `synthetic_validation_only`.
- **`routes_lifecycle.py`** defaults to `InMemorySaver` when no PostgreSQL DSN is passed in unit tests; wire `PostgresCheckpointSaver` into production API lifespan/factory alongside `tradeshock_app` non-owner DB role + `SET LOCAL app.current_tenant_id`.
- **Release status:** Hardened, production-oriented MVP undergoing qualification — **NOT** certified production-ready.
