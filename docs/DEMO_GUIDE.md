# TradeShock — 3–5 Minute Demo Script

Two structured walkthroughs: one for **business stakeholders** (outcomes & trust) and one for **technical reviewers** (architecture & resilience).

---

## Track A: Product Walkthrough (3–4 Minutes)

**Setup (local low-RAM):**
```bash
./scripts/start-db.sh
uv run alembic -c packages/database/alembic.ini upgrade head
uv run python -m tradeshock_api.action_receiver --port 8091  # Terminal 1
ACTION_DISPATCH_ENABLED=true ACTION_RECEIVER_BASE_URL=http://127.0.0.1:8091 \
  uv run uvicorn tradeshock_api.main:app --port 8000          # Terminal 2
pnpm dev:web                                                  # Terminal 3
```
Open `http://127.0.0.1:3000`.

1. **Live Readiness & Tenant Isolation (`0:00–0:30`)**
   - Show the live PostgreSQL readiness pill (real DB latency, zero mocked health indicators).
   - Register or sign in as a tenant owner (`Argon2id` + `HttpOnly` session).
2. **Command Center & Synthetic Boundary (`0:30–1:00`)**
   - Seed the synthetic supply chain (clearly labelled `synthetic_validation_only`).
   - Show how the UI immediately answers: *what changed, what is exposed, what needs human approval.*
3. **External Signal & Corroboration (`1:00–1:45`)**
   - Open **Intelligence Feed**; ingest or sync a disruption event (or a real article from `gcaptain.com/feed/`).
   - Open the event detail drawer to show **independent corroborating observations**, reliability score, and deterministic exposure mapping.
4. **Grounded Investigation & Conflict Preservation (`1:45–2:30`)**
   - Trigger an investigation; point out the **6-stage trace** (`precheck` → `evidence_review` → `contradiction_check` → `impact_scoping` → `synthesis` → `uncertainty_review`).
   - Highlight the explicit separation between **deterministic exposure facts**, **retrieved pgvector SOP evidence**, and **bounded LLM interpretation** — plus preserved conflicting reports.
5. **Deterministic Scenarios (`2:30–3:00`)**
   - Open **Scenarios** and run best/base/worst comparison (`10d / 30d / 60d`). Emphasize: **100% Python `Decimal`, never LLM arithmetic.**
6. **Human Approval, Dispatch & Read-Back (`3:00–3:45`)**
   - Open **Decisions & Approvals**, queue an action, approve it (bound to exact `SHA-256` payload hash), execute (dry-run or live against the controlled receiver), and show the **receipt ID + independent read-back verification badge**.
7. **Audit Trail (`3:45–4:00`)**
   - Open **Audit & Governance** and filter by correlation ID to trace every step from ingestion to verified execution.

---

## Track B: Engineering Deep-Dive (5 Minutes)

Walk reviewers through these five files/commands in order:

1. **Pure Domain Isolation & SSRF Defense:** [`packages/domain/src/tradeshock_domain/security.py`](../packages/domain/src/tradeshock_domain/security.py) — NAT64 `64:ff9b::/96` unwrapping + `test_v03_ssrf_qualification.py`.
2. **Scheduled Worker & Crash Recovery:** [`apps/api/src/tradeshock_api/poll_sources.py`](../apps/api/src/tradeshock_api/poll_sources.py) — `SELECT ... FOR UPDATE SKIP LOCKED` lease claiming + stale `running` recovery.
3. **LLM Fallback & Grounding:** [`packages/agent-runtime/src/tradeshock_agent_runtime/fallback.py`](../packages/agent-runtime/src/tradeshock_agent_runtime/fallback.py) + [`v03-live-llm-evidence.json`](project-execution/v03-live-llm-evidence.json) — OpenRouter → Groq fallback + strict citation check.
4. **Governed Dispatch & Read-Back:** [`apps/api/src/tradeshock_api/services_dispatch.py`](../apps/api/src/tradeshock_api/services_dispatch.py) + [`action_receiver.py`](../apps/api/src/tradeshock_api/action_receiver.py) — unique idempotency key, `409` on hash mismatch, GET read-back.
5. **RLS & Restore Drill:** Run `./scripts/drill-backup-restore.sh` and `TEST_POSTGRES_URL=... uv run pytest tests/integration/test_v03_pg_rls.py -v`.
