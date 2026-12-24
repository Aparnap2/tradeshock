# TradeShock Engineering Case Study

> How a supply-chain disruption reference platform was hardened from MVP to a verified development release candidate (`v0.3-rc`) through adversarial testing, real-network debugging, and honest qualification gates.

This document is written for technical founders, CTOs, and engineering leaders evaluating how we design, debug, and harden AI-native operational systems.

---

## 1. The Real Problem We Solved

Most AI supply-chain demos stop at *"alert + LLM summary."* In real operations, that fails in five predictable ways:

1. **LLM hallucinated math** — financial exposure drifts between prompts.
2. **Uncited or fabricated evidence** — operators cannot audit *why* an alert fired.
3. **Hostile external feeds** — prompt injection and SSRF turn ingestion into an attack vector.
4. **Unbounded agent side effects** — retries duplicate supplier emails, POs, or tickets.
5. **Silent failure after restart** — in-memory queues, rate limits, and checkpoints vanish.

TradeShock separates responsibilities cleanly:
- **Python `Decimal` domain engine** (`impact_v1.0.0`) owns every financial calculation.
- **PostgreSQL 16 + pgvector + RLS** owns authoritative state, corroborations, durable LangGraph checkpoints, rate limits, and outbox dispatches.
- **External policy engine + SHA-256 payload-bound approval** sits *outside* the LLM.
- **Persistent HTTP receiver + independent read-back verification** confirms executed actions match the approved hash.

---

## 2. Hard Bugs Caught & Fixed (Real Production Lessons)

### Case 1 — RFC 6052 NAT64 False-Positive SSRF Block
- **Symptom:** Fetching `https://api.gdeltproject.org/...` failed with `AuthorizationError: Outbound URL resolves to a blocked private or loopback IP.`
- **Investigation:** Instead of weakening SSRF protections, we inspected live `socket.getaddrinfo` results. This host runs behind a **DNS64/NAT64 gateway** (`64:ff9b::/96`), so `api.gdeltproject.org` returned both public IPv4 `104.197.47.124` and NAT64 IPv6 `64:ff9b::68c5:2f7c`. Python 3.12 marks the entire `64:ff9b::/96` range as `is_reserved=True`, tripping our SSRF check on every DNS64-synthesized public website.
- **Fix:** Updated [`security.py`](../packages/domain/src/tradeshock_domain/security.py) to unwrap **NAT64 (`64:ff9b::/96`)** and **IPv4-mapped IPv6 (`::ffff:0:0/96`)** addresses and validate the *embedded* IPv4 address against all blocked ranges.
- **Result:** 28/28 adversarial SSRF tests pass (`127.0.0.1`, RFC1918, `169.254.169.254`, NAT64-wrapped metadata/loopback, redirect-to-metadata all blocked) while `data.gdeltproject.org`, `gcaptain.com/feed/`, and `feeds.bbci.co.uk/news/world/rss.xml` all returned **`HTTP 200`** live.

### Case 2 — Live LLM Returning `HTTP 200 OK` Yet Failing Validation
- **Symptom:** During M5 live testing, all three OpenAI-compatible providers (`OpenRouter`, `Groq primary`, `Groq secondary`) returned `HTTP 200 OK`, yet every call fell back to `MOCK_LLM`.
- **Root cause:** The system prompt instructed `"Return JSON matching the schema"` without embedding the exact field names (`summary`, `claim_type`, `cited_evidence_ids`) required by `LiveInvestigationSynthesis`. JSON-mode models invented valid JSON with mismatched keys.
- **Fix:** Added explicit JSON schema keys and allowed values directly in `_maybe_live_llm_synthesis` ([`routes_lifecycle.py`](../apps/api/src/tradeshock_api/routes_lifecycle.py)).
- **Result:** Immediate live proof via Groq `qwen/qwen3.8-27b` fallback (`engine_mode="LIVE_LLM"`, `644ms`, `275` tokens, exact cited evidence UUID verified — [`v03-live-llm-evidence.json`](project-execution/v03-live-llm-evidence.json)).

### Case 3 — Concurrency Races & Restart State Loss
- **Defects found in adversarial audits (Cycles 1–3):**
  - Concurrent approval + execution requests raced without row locks.
  - Duplicate event ingestion under concurrency threw `500` on unique violations.
  - In-process rate limiting and in-memory LangGraph checkpoints reset on API restart.
- **Fixes:**
  - `SELECT ... FOR UPDATE` row locks on approvals/executions/model promotion.
  - Nested savepoints (`begin_nested()`) for idempotent ingestion and action creation.
  - `SELECT ... FOR UPDATE SKIP LOCKED` scheduler leasing + stale `running` run recovery (`worker_interrupted` audit evidence).
  - Durable `PostgresCheckpointSaver` + PostgreSQL `observability.rate_limit_buckets` wired into the FastAPI request path.
  - Transaction-local `set_config('app.current_tenant_id', :tid, true)` + fail-closed RLS verified under a `NOLOGIN NOSUPERUSER NOBYPASSRLS` probe role.

### Case 4 — Supply-Chain CVEs Cleared to Zero
- **Before:** `pnpm audit --prod` flagged **5 advisories** (2 moderate, 3 high) across `postcss` (via `next`) and `zod` `^3.24.0`.
- **Fix:** Added `postcss: ">=8.5.23"` override in `pnpm-workspace.yaml` (pnpm 12 format) and upgraded to **`zod ^4.6.6`** (migrating to `z.guid()`, `z.email()`, `z.record(z.string(), z.unknown())`).
- **After:** **`No known vulnerabilities found`** in both `pnpm audit --prod` and `uvx pip-audit`.

### Case 5 — Governed Action Execution Without Fake "Success"
- Replaced mock dispatch with an outbox table (`actions.action_dispatches`), unique `(tenant_id, idempotency_key)`, bounded retries, and **independent read-back GET verification** against a persistent SQLite receiver (`action_receiver.py`).
- If the receiver echoes a tampered receipt or hash mismatch, the action fails closed with an audit record instead of reporting success.

---

## 3. Measured Results (`v0.3-rc`)

| Metric | Measured Value | Evidence |
| --- | --- | --- |
| Backend + PG16 test suite | **125 passed, 1 warning (16.38s)** | `pytest --cov` w/ `TEST_POSTGRES_URL` |
| Total backend coverage | **90.67%** (gate ≥80%) | `pytest --cov` |
| Strict typing (`mypy`) | **73 source files, 0 issues** | `mypy packages apps/api/src` |
| OpenSpec strict validation | **15 passed, 0 failed** | `openspec validate --strict --all` |
| Live DB restart RTO (Cycle 2) | **0.64s** (`503` → `200`, 0 data loss) | `qualification-cycle-2.md` |
| Dependency vulnerabilities | **0** (`pip-audit` & `pnpm audit --prod`) | [`v03-hardening-evidence.json`](project-execution/v03-hardening-evidence.json) |
| Bandit static scan (16,362 LOC) | **0 High / 1 Medium / 1 Low** | `B314` on `ET.fromstring` (DTD blocked) |
| Backup → restore drill | **44 tables / 7 tenants / 5 events** | [`drill-backup-restore.sh`](../scripts/drill-backup-restore.sh) |
| Corrupted archive restore | **Rejected non-zero, primary untouched** | [`v03-release-qualification-report.md`](project-execution/v03-release-qualification-report.md) |
| Responsive mobile viewport (`390×844`) | **`0px` horizontal overflow, 0 `404`s** | [`capture-e2e-demo.mjs`](../scripts/capture-e2e-demo.mjs) |

---

## 4. Honest Boundaries

- Internal tenant suppliers, purchase orders, contracts, and SOP documents remain **`synthetic_validation_only`**.
- The controlled receiver is a persistent local HTTP service — **no real supplier is contacted**.
- `trivy`, `semgrep`, and `gitleaks` are not installed in this dev environment; a 72-hour wall-clock soak test, disk-exhaustion simulation, and hosted cloud deployment remain deferred.
- `api.gdeltproject.org` DOC API timed out on TLS from this host; GDELT bulk manifest + public maritime/world RSS feeds succeeded cleanly.

See the full qualification matrix in [v03-release-qualification-report.md](project-execution/v03-release-qualification-report.md).
