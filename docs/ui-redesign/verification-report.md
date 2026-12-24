# TradeShock Control Tower UI Redesign — Verification Report

**Branch:** `feat/ui-control-tower-redesign` (branched from `0c9cf0c`)  
**Backend Stack:** PostgreSQL 16 (`pgvector/pgvector:pg16`, Alembic `0001` → `0005`), FastAPI `/api/v1`  
**Frontend Stack:** Next.js 15.5.31 App Router, strict TypeScript, Zod, zero extra UI dependencies

## 1. Screens Implemented

All 8 screens consume live persisted FastAPI + PostgreSQL responses with zero hardcoded business metrics:

1. **Command Center** (`CommandCenterView.tsx`) — Lifecycle rail, high/critical signal count, active investigations, awaiting approval count, open PO exposure, priority intelligence queue, real audit-derived recent activity, explicit qualification banner (`MOCK_LLM`, `synthetic_validation_only`, synthetic fixture notice).
2. **Intelligence Feed** (`IntelligenceFeedView.tsx`) — Searchable/filterable event feed, severity/category badges, synthetic attribution, detail drawer, one-click investigation trigger.
3. **Investigation Workspace** (`InvestigationWorkspaceView.tsx`) — Master-detail layout, thread ID, preserved conflicts, explicit separation between deterministic exposure records and bounded LLM interpretation, Evidence Explorer, execution trace.
4. **Supply Network** (`SupplyNetworkView.tsx`) — Suppliers, sites, SKUs, purchase orders, inventory positions, shipments.
5. **Scenario Intelligence** (`ScenarioIntelligenceView.tsx`) — Deterministic Python `Decimal` (`impact_v1.0.0`) best/base/worst comparison form, persisted runs table, relative cost bars, stockout counts.
6. **Decisions & Approvals** (`DecisionsApprovalsView.tsx`) — External policy banner, ranked mitigation recommendations with trade-offs & preconditions, queue approval request, approve/reject, dry-run execute, independent verification status, SHA-256 payload hash display.
7. **Agent Operations** (`AgentOperationsView.tsx`) — LangGraph run telemetry, recorded tokens/budget, usage telemetry count, ML candidate registry (`synthetic_validation_only`), synthetic baseline runner, owner promotion gate.
8. **Audit & Governance** (`AuditGovernanceView.tsx`) — RBAC-gated (`viewer` restricted), filterable by outcome & global search, timestamp, event type, actor, correlation ID, payload hash, detail drawer.

## 2. Live E2E Playwright Verification

Executed against live PostgreSQL 16 (`pgvector/pgvector:pg16`), FastAPI, and Next.js 15 production build via [capture-e2e-demo.mjs](../../scripts/capture-e2e-demo.mjs):

- Sign-in & live readiness (`1440×900`): [01-signin-and-readiness.png](../assets/01-signin-and-readiness.png)
- Command Center seeded + disruption ingested (`1440×900`): [02-command-center-seeded.png](../assets/02-command-center-seeded.png)
- Investigation Workspace + conflicts preserved (`1440×900`): [03-investigation-evidence.png](../assets/03-investigation-evidence.png)
- Scenario Intelligence (`1440×900`): [04-scenarios.png](../assets/04-scenarios.png)
- Decisions & Approvals (queue → approve → execute dry-run → verified, `1440×900`): [04-decisions-approvals.png](../assets/04-decisions-approvals.png)
- Agent Operations (`1440×900`): [07-agent-operations.png](../assets/07-agent-operations.png)
- Audit & Governance Explorer (`1440×900`): [04-audit-trail.png](../assets/04-audit-trail.png)
- Responsive viewports:
  - Laptop `1280×720` (`horizontal_overflow=0px`): [08-laptop-command-center.png](../assets/08-laptop-command-center.png)
  - Tablet `768×1024` (`horizontal_overflow=0px`): [06-tablet-command-center.png](../assets/06-tablet-command-center.png)
  - Mobile `390×844` (CSS tightened to eliminate initial `25px` overflow): [05-mobile-command-center.png](../assets/05-mobile-command-center.png)
- Recordings: [e2e-demo.gif](../assets/e2e-demo.gif), [e2e-demo.webm](../assets/e2e-demo.webm)

## 3. LLM Fallback Chain (Context7-Verified)

Added `FallbackLLMProvider` and `build_llm_provider_from_settings` in `packages/agent-runtime/src/tradeshock_agent_runtime/fallback.py` plus Groq settings in `packages/contracts/src/tradeshock_contracts/config.py`:

- **Primary (OpenRouter free):** `liquid/lfm-3-1.7b:free` (`https://openrouter.ai/api`)
- **Primary fallback (Groq free tier):** `qwen/qwen3.8-27b` (`https://api.groq.com/openai`, live-verified `346ms` Pydantic JSON response; defaults to `reasoning_effort="none"`)
- **Secondary fallback (Groq free tier):** `openai/gpt-oss-120b` (`use_max_completion_tokens=True`, `reasoning_effort="low"`, live-verified `447ms`)
- Context7 Groq deprecation docs (`https://console.groq.com/docs/deprecations`) confirm `llama-3.1-8b-instant` and `llama-3.3-70b-versatile` were deprecated on `08/16/26` for free/developer tiers and replaced by `openai/gpt-oss-20b`, `openai/gpt-oss-120b`, and `qwen/qwen3.8-27b`.
- `BudgetExceededError` deliberately propagates without falling back across providers.

## 4. Known Limitations & Remaining Production-Readiness Gaps

- Initial browser load emits one expected `401` on `GET /api/v1/auth/me` before sign-in (the `/favicon.ico` `404` is fixed via `apps/web/src/app/icon.svg`, and `390×844` mobile overflow is now `0px`).
- API lifespan still executes investigations in deterministic `MOCK_LLM` mode; `build_llm_provider_from_settings` is verified and ready to wire into an opt-in live-LLM mode.
- `PostgresCheckpointSaver`, DB-backed `consume_rate_limit`, and transaction-local `set_config('app.current_tenant_id', ...)` are now wired into the API routes/deps on PostgreSQL (Cycle 3); production deployments still need a dedicated non-owner DB role.
- Frontend production audit (`pnpm audit --prod`) is now **0 known vulnerabilities** after overriding `postcss >=8.5.23` and upgrading `zod` to `^4.6.6`.
- ML pipeline remains strictly `synthetic_validation_only`.
- `trivy`, `semgrep`, and `gitleaks` are not installed locally; 24–72h soak test and disk exhaustion tests have not been executed.
