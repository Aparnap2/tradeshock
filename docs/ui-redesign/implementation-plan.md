# TradeShock UI/UX Redesign Implementation Plan

## Baseline & Constraints
- Branch: `feat/ui-control-tower-redesign` (branched from hardened `audit/production-readiness-v0.1` at `0c9cf0c`; **never** merge directly to `main`).
- Stack preserved: Next.js 15 App Router, React 19, TypeScript strict (`noUncheckedIndexedAccess`), Zod validation, zero unnecessary frontend dependencies (inline SVG icons, pure CSS design tokens & proportional bar visualizations).
- Backend preserved: All 12 PostgreSQL schemas, 5 reversible Alembic migrations, FastAPI `/api/v1/*` routes, Argon2id auth, policy engine, payload-bound SHA-256 approvals, LangGraph runtime, and fail-closed RLS remain untouched.

## Visual Direction
- **Primary theme:** Dark operational intelligence control tower (`#090d14` canvas, `#0f1520` elevated surface, `#1a2333` crisp hairline borders, restrained `#38bdf8`/`#0ea5e9` cyan-blue accent, `#f59e0b` amber warnings, `#ef4444` critical risk, `#10b981` verified healthy).
- **Typography:** Crisp sans-serif hierarchy with `tabular-nums` for financial, quantity, latency, and token metrics; monospace strictly for IDs, hashes, formulas, and correlation IDs.
- **Density & clarity:** Compact, scannable Linear/Datadog/Palantir-inspired layout with clear visual separation between **Deterministic Facts / Calculations** and **AI / Mock-LLM Interpretations**.

## Navigation & API-to-Screen Mapping
| Screen | Route/View Key | Live Backend APIs Reused | Backend Gaps / Honest Disclosures |
| --- | --- | --- | --- |
| Command Center | `command` | `health/ready`, `suppliers`, `events`, `exposure/events/{id}`, `investigations`, `scenarios`, `recommendations`, `actions`, `audit` | Zero fake activity feeds; empty tenants see actionable empty state + labelled synthetic seed button |
| Intelligence Feed | `intelligence` | `events`, `events/ingest`, `events/{id}` (review), `sources`, `exposure/events/{id}`, `investigations` | External live feeds not wired yet; manual & synthetic ingestion supported |
| Investigations | `investigations` | `investigations`, `events`, `scenarios`, `recommendations` | LLM synthesis runs in `MOCK_LLM` mode; durable `PostgresCheckpointSaver` exists & ready for prod lifespan |
| Supply Network | `network` | `suppliers`, `supplier-sites`, `skus`, `purchase-orders`, `inventory`, `shipments`, `imports/suppliers`, `imports/seed-synthetic-demo` | Network rendered as structured exposure-linked tables (no decorative fake graph) |
| Scenarios | `scenarios` | `scenarios` (`GET`/`POST`), `investigations` | All values computed server-side by `impact_v1.0.0` (`Decimal`) |
| Decisions & Approvals | `decisions` | `recommendations` (`GET`/`PATCH`), `actions` (`GET`/`POST`/`{id}/execute`), `approvals/{id}` | Dry-run sandbox default; forbidden autonomous payments hard-blocked by backend |
| Agent Operations | `agents` | `investigations` (traces/tokens/steps), `usage`, `models` (`GET`/`run-synthetic-baseline`/`{id}/promote`) | Clearly distinguishes zero telemetry from unavailable metrics; ML strictly `synthetic_validation_only` |
| Audit & Governance | `audit` | `audit` | Displays actor, tenant, event type, outcome, correlation ID, payload hash, metadata drawer |

## Component Architecture (`apps/web/src/`)
- `lib/env.ts` — Zod-validated API base URL
- `lib/api.ts` — Complete typed REST client covering every existing `/api/v1/*` endpoint
- `components/Icons.tsx` — Minimal 16px SVG icon set (zero deps)
- `components/Primitives.tsx` — `Badge`, `LifecycleRail`, `DetailDrawer`, `EmptyState`, `SkeletonBlock`
- `components/CommandCenterView.tsx`
- `components/IntelligenceFeedView.tsx`
- `components/InvestigationWorkspaceView.tsx`
- `components/SupplyNetworkView.tsx`
- `components/ScenarioIntelligenceView.tsx`
- `components/DecisionsApprovalsView.tsx`
- `components/AgentOperationsView.tsx`
- `components/AuditGovernanceView.tsx`
- `components/WorkspaceShell.tsx` — Collapsible sidebar, responsive drawer, sticky topbar, search, auth/register screen

## Verification & Accessibility Criteria
- Keyboard-accessible buttons, tabs, search inputs, drawers (`Escape` to close), `aria-current`, `aria-label`, `role="status"` / `role="alert"`, high-contrast dark theme.
- Tested across `1440x900` (desktop), `1280x720` (laptop), `768x1024` (tablet), and `390x844` (mobile).
- All quality gates green: Prettier, ESLint (`--max-warnings=0`), `tsc --noEmit`, Vitest, `next build`, Playwright live E2E capture against PostgreSQL 16 + FastAPI.
