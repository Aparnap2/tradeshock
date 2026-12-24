# TradeShock v0.3 — Release Qualification Report

**Branch:** `feat/v03-real-world-intelligence` (`main` untouched pending PR review)  
**Verdict:** **Qualified development release candidate** — NOT yet a production certification.  
**OpenSpec change:** `openspec/changes/add-v03-release-qualification`

## 1. Root-Cause Diagnosis: GDELT / SSRF Block

- **Finding:** This host uses DNS64/NAT64 (`64:ff9b::/96`, RFC 6052). `api.gdeltproject.org` resolves to both public IPv4 `104.197.47.124` and NAT64 IPv6 `64:ff9b::68c5:2f7c`. Python 3.12 marks `64:ff9b::/96` as `is_reserved=True`, causing `validate_outbound_url` to falsely reject public websites on DNS64 networks.
- **Fix (no SSRF weakening):** Updated `packages/domain/src/tradeshock_domain/security.py` to unwrap RFC 6052 NAT64 (`64:ff9b::/96`) and IPv4-mapped IPv6 (`::ffff:0:0/96`) addresses and apply full `_is_blocked_ip` checks to the embedded IPv4 target. Private, loopback, link-local, metadata, multicast, reserved, and unspecified addresses remain strictly blocked — including when wrapped in NAT64 or IPv4-mapped IPv6.
- **Live public feed outcomes (through SSRF-guarded `fetch_url_text`):**
  - `http://data.gdeltproject.org/gdeltv2/lastupdate.txt` (GDELT bulk manifest): **HTTP 200** (`319 bytes`, `20261224061500.export.CSV.zip`)
  - `https://gcaptain.com/feed/` (maritime RSS): **HTTP 200** (`5` live records)
  - `https://feeds.bbci.co.uk/news/world/rss.xml` (world news RSS): **HTTP 200** (`5` live records)
  - `https://api.gdeltproject.org/api/v2/doc/doc` (DOC API): SSL handshake timeout (bulk feed + public RSS serve as reliable non-DOC alternatives)

## 2. Real End-to-End Scenario Evidence

Archived in [v03-release-qual-evidence.json](v03-release-qual-evidence.json):
- **External event (real, `is_synthetic=false`):** `"Mideast LNG Export Recovery Hinges on Aging and Vulnerable Fleet"` from live `gcaptain.com/feed/` via NAT64-safe SSRF guard.
- **Semantic context & retrieval:** Local `BAAI/bge-small-en-v1.5` (384-dim) in PostgreSQL 16 + pgvector (SOP fixture explicitly marked `synthetic_validation_only`).
- **Live grounded LLM investigation:** `engine_mode="LIVE_LLM"`, `tokens_used=369`, `failure_reason=null` (Groq `qwen/qwen3.8-27b` fallback).
- **Approval + HTTP dispatch + read-back:** `status="verified"`, `receipt_id="rcpt-ce66f94cf6bb4e6e807a99cf740eec30"`, `readback_http=200`, `payload_hash_match=true` against controlled persistent SQLite receiver.

## 3. Qualification Matrix

| Qualification Area | Status | Evidence / Notes |
| --- | --- | --- |
| GDELT/public feed consumption (no SSRF weakening) | **Passed** | GDELT bulk + gCaptain RSS + BBC RSS all `HTTP 200` through `fetch_url_text`; DOC API timed out on TLS |
| Adversarial DNS / SSRF suite (incl. NAT64 & IPv4-mapped) | **Passed** | `tests/unit/test_v03_ssrf_qualification.py` (28 parametrized + redirect tests) |
| Accelerated scheduler soak w/ injected crash | **Passed** | `tests/integration/test_v03_pg_qualification.py` (6 cycles, crash on cycle 3, 1 recovered run, 1 canonical event, `duplicate_count=5`, lease cleared) — **NOT a 72h wall-clock soak** |
| PG16 connection-pool saturation recovery | **Passed** | `pool_size=2, max_overflow=0`, 4 concurrent queries + post-burst health check succeeded |
| Non-owner RLS on v0.3 tables | **Passed** | `tests/integration/test_v03_pg_rls.py` (`event_corroborations`, `action_dispatches`) |
| Concurrent action dispatch / idempotency | **Passed** | `tests/integration/test_v03_pg_dispatch.py` (1 outbox row, 1 verified receipt) |
| Backup → restore drill (happy path) | **Passed** | `scripts/drill-backup-restore.sh` (`44` tables, `7` tenants, `5` events, `0007_v03_real_world_engine`) |
| Corrupted backup archive rejection | **Passed** | `pg_restore --list` exited non-zero on corrupt dump; primary DB untouched |
| Bandit static security scan (16,362 LOC) | **0 High / 1 Medium / 1 Low** | 1 Medium `B314` (`ET.fromstring` in `connectors.py`, mitigated by DTD/entity block; `defusedxml` follow-up) |
| Dependency scans (`pnpm audit --prod`, `pip-audit`) | **Passed** | `No known vulnerabilities found` (both) |
| `trivy`, `semgrep`, `gitleaks` | **Not run** | Not installed locally |
| 72-hour wall-clock soak test | **Deferred** | Requires dedicated long-running environment |
| Disk exhaustion simulation | **Deferred** | Not simulated against live host filesystem |
| Real customer business data (suppliers/POs/contracts) | **Not present** | Internal business records remain `synthetic_validation_only` |
| Production deployment topology | **Deferred** | No hosted production environment provisioned yet |
