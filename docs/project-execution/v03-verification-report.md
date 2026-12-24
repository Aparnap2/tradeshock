# TradeShock v0.3 — Real-World Intelligence Engine Verification Report

**Branch:** `feat/v03-real-world-intelligence` (`main` untouched)  
**Database:** PostgreSQL 16 (`pgvector/pgvector:pg16`, port `5439`, Alembic `0007_v03_real_world_engine`)  
**Scope:** End-to-end proof across M0–M9 with honest capability truth tiers.

## 1. Capability Truth Tiers

| Capability | Truth Tier | Evidence |
| --- | --- | --- |
| Schema `0007` + RLS policies | **Operationally proven** | PG16 `upgrade`/`downgrade`/`upgrade` + `test_v03_pg_rls.py` (non-owner `NOLOGIN NOSUPERUSER NOBYPASSRLS` role) |
| Local semantic embeddings (`BAAI/bge-small-en-v1.5`, 384-dim) | **Operationally proven** | Real fastembed ONNX CPU inference stored in pgvector in M2 & M8 scenario (`v03-live-scenario-evidence.json`) |
| Cross-source corroboration & reliability scoring | **Operationally proven** | Two independent domains (`reuters.com`, `apnews.com`) merged into 1 canonical event (`independent_source_count=2`, `corroboration_score=0.7500`) in PG16 & M8 |
| Scheduled polling worker (`FOR UPDATE SKIP LOCKED`) & crash recovery | **Verified** | `poll_sources.py` + `services_connectors.py`; 6 unit + 2 PG16 concurrency/recovery tests (`test_v03_pg_scheduler.py`) |
| Grounded live LLM synthesis (`OpenRouter → Groq`) | **Operationally proven** | Explicit JSON schema prompt fix; Groq `qwen/qwen3.8-27b` returned `engine_mode="LIVE_LLM"` with verified citation & persisted usage (`v03-live-llm-evidence.json`, `v03-live-scenario-evidence.json`) |
| Governed HTTP action dispatch + controlled receiver + read-back | **Operationally proven** | Persistent SQLite receiver + outbox + read-back GET verified hash match (`rcpt-a5430cb1a5654f699db9654bd3bc4e87`); concurrent PG16 execute test yields 1 row |
| Backup → restore drill | **Operationally proven** | `scripts/drill-backup-restore.sh` restored `44` tables / `7` tenants / `5` events at `0007_v03_real_world_engine` into scratch DB; primary untouched |
| Dependency vulnerability scans | **Verified** | `pnpm audit --prod`: `No known vulnerabilities found`; `uvx pip-audit`: `No known vulnerabilities found` |
| Frontend corroboration & dispatch surfaces | **Verified** | `IntelligenceFeedView.tsx`, `DecisionsApprovalsView.tsx`, `api.ts` Zod schemas; Prettier, ESLint, `tsc --noEmit`, Vitest (`2/2`), Next.js 15 build (`16/16` static pages) |
| Live public GDELT/RSS fetch from this host | **Blocked by local DNS / SSRF guard** | `AuthorizationError: Outbound URL resolves to a blocked private or loopback IP.` recorded honestly in `v03-live-scenario-evidence.json`; SSRF guard behaved as designed |
| Internal supply-chain fixtures & ML | **Synthetic only (`synthetic_validation_only`)** | Clearly labelled synthetic suppliers/POs/contracts/SOP/events; no real supplier contacted |

## 2. Notable Real Defects Caught & Fixed During M4–M8

1. **Missing JSON schema fields in `_maybe_live_llm_synthesis` prompt (M5):** All three real LLM endpoints returned `HTTP 200 OK` yet failed Pydantic validation because the prompt omitted the exact JSON keys (`summary`, `claim_type`, `cited_evidence_ids`). Fixed in `routes_lifecycle.py`; live synthesis immediately succeeded (`LIVE_LLM`, `644ms`).
2. **Hardcoded `/tmp` default in `action_receiver.py` (M6):** Caught by Ruff `S108` and switched to `var/tradeshock-action-receiver.sqlite3`.
3. **PG16 `session.add_all` flush order in scheduler tests (M4):** Caught `ForeignKeyViolation`; fixed by flushing tenant before dependent source row.

## 3. Evidence Archives

- [v03-live-llm-evidence.json](v03-live-llm-evidence.json)
- [v03-hardening-evidence.json](v03-hardening-evidence.json)
- [v03-live-scenario-evidence.json](v03-live-scenario-evidence.json)
- [v03-master-checklist.md](v03-master-checklist.md)
- [scripts/drill-backup-restore.sh](../../scripts/drill-backup-restore.sh)

## 4. Remaining Honest Caveats

- `trivy`, `semgrep`, and `gitleaks` are not installed locally.
- 24–72h continuous soak test and disk-exhaustion simulations were not run.
- Production deployments should use a dedicated non-owner PostgreSQL runtime role so RLS applies unconditionally.
- Real external GDELT/RSS ingestion requires public DNS resolution in a networked environment (synthetic fallback remains explicitly labelled).
- `feat/v03-real-world-intelligence` is pushed for review; `main` remains untouched.
