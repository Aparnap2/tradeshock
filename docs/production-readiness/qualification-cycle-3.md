# Qualification Cycle 3 — API-Wired Production Hardening

**Branch:** `feat/production-hardening-v0.2` (branched from `feat/ui-control-tower-redesign` at `6603545`)  
**Scope:** Close remaining API-wiring, frontend dependency, and responsive UI hardening gaps identified after Qualification Cycle 2 and the Control Tower UI redesign.

## 1. Remediations Applied

| Area | Change | Verification |
| --- | --- | --- |
| **Distributed Rate Limiting (API)** | Wired PostgreSQL-backed `consume_rate_limit` into `apps/api/src/tradeshock_api/main.py` middleware for `/api/v1/auth/login` and `/api/v1/auth/register` (with fail-safe in-memory fallback on SQLite/DB errors) | `test_api_auth_rate_limit_persists_across_app_restarts` **PASSED** (`401` → `429` across two separate `create_app()` instances) |
| **Durable LangGraph Checkpointing (API)** | Wired `PostgresCheckpointSaver` into `create_investigation` (`apps/api/src/tradeshock_api/routes_lifecycle.py`) via `asyncio.to_thread` when running on PostgreSQL | `test_api_investigation_persists_durable_langgraph_checkpoint` **PASSED** (verified row count `>= 1` in `investigations.langgraph_checkpoints`) |
| **Fail-Closed RLS Session Context (API)** | Bound transaction-local `SELECT set_config('app.current_tenant_id', :tid, true)` in `get_auth_context` (`apps/api/src/tradeshock_api/deps.py`) on PostgreSQL sessions | Verified across full PG16 suite + `test_fail_closed_postgresql_rls_enforced_for_app_role` **PASSED** |
| **Frontend Supply-Chain CVEs** | Overrode `postcss >=8.5.23` in `pnpm-workspace.yaml` (eliminated 2 moderate + 2 high advisories) and upgraded `zod` to `^4.6.6` with `z.guid()`, `z.email()`, `z.record(z.string(), z.unknown())` | `pnpm audit --prod`: **No known vulnerabilities found** (was 5) |
| **UI Polish & Console Hygiene** | Added `apps/web/src/app/icon.svg` (eliminated `/favicon.ico` `404`) and tightened `@media (max-width: 780px)` layout rules | Live Playwright check: `horizontal_overflow=0px` at `1440×900`, `1280×720`, `768×1024`, and `390×844`; zero `404` errors |
| **LLM Fallback Chain** | Added `FallbackLLMProvider` + `build_llm_provider_from_settings` (`liquid/lfm-3-1.7b:free` OpenRouter primary → Groq `qwen/qwen3.8-27b` → `openai/gpt-oss-120b`), Context7-verified against Groq deprecation docs | Live smoke test returned Pydantic-validated JSON via Groq `qwen/qwen3.8-27b` in `346ms` |

## 2. Verification Gate Results

- `uv run --no-sync ruff check packages apps/api/src ml tests`: **All checks passed**
- `uv run --no-sync mypy packages apps/api/src ml`: **Success: no issues found in 47 source files**
- `uv run --no-sync pytest -q` (SQLite unit suite): **37 passed, 12 skipped** (PostgreSQL tests run separately below)
- Real PostgreSQL 16 (`pgvector/pgvector:pg16`, port `5439`) + Mockoon CLI:
  - Alembic `0001` → `0005` → `downgrade base` → `upgrade head`: **PASSED**
  - `pytest tests/adversarial/ tests/integration/ -v`: **13 passed in 7.20s**
- `pnpm audit --prod`: **No known vulnerabilities found**
- `pnpm format:check && pnpm lint:web && pnpm typecheck:web && pnpm test:web && pnpm build:web`: **ALL PASSED** (Vitest `2/2`, Next.js 15.5.31 production build, `/icon.svg` emitted)
- Live Playwright E2E (`scripts/capture-e2e-demo.mjs`):
  - `1440×900`: `horizontal_overflow=0px`
  - `1280×720`: `horizontal_overflow=0px`
  - `768×1024`: `horizontal_overflow=0px`
  - `390×844`: `horizontal_overflow=0px`
  - Console errors: only expected unauthenticated `GET /api/v1/auth/me` `401` before sign-in (zero `404`s, zero page errors)
- `openspec validate --strict --all`: **12 passed, 0 failed** (unchanged specs from prior run)

## 3. Honest Remaining Limitations (Not Claimed Complete)

- Default API `create_investigation` still executes deterministic `MOCK_LLM` synthesis; live OpenRouter/Groq `FallbackLLMProvider` is tested and ready for opt-in wiring.
- Production deployments should configure a dedicated non-owner, non-superuser PostgreSQL role so fail-closed RLS policies enforce isolation even for application queries (superusers/table owners bypass RLS by default unless `FORCE ROW LEVEL SECURITY` + non-owner role is used).
- `trivy`, `semgrep`, and `gitleaks` are not installed locally; 24–72h continuous soak test and disk-exhaustion simulations have not been executed.
- ML pipeline remains strictly `synthetic_validation_only`.
- Not merged to `main`; awaiting PR review.
