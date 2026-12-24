# Security Audit Report (OWASP ASVS L1 Baseline + Selective L2)

> Scope: Static inspection + live PostgreSQL 16 adversarial tests on branch `audit/production-readiness-v0.1`. This is a verification summary, **not** an external certification.

## Verified Controls
- **Authentication & Enumeration:** Argon2id hashing (`argon2-cffi`), SHA-256 hashed opaque sessions, dummy Argon2id verification on unknown email (mitigates timing enumeration), sliding-window brute-force rate limit (`429 Too Many Requests` verified on burst of 32 login requests).
- **Authorization & Tenant Isolation:** Server-side `AuthContext` ignores client `X-Tenant-ID`. Fixed cross-tenant `source_id` reference injection (`AUD-07`), tenant-scoped `ml.model_versions` reads & promotion (`AUD-04`).
- **Approval & Execution Safety:** External policy engine hard-blocks `execute_payment`, `autonomous_purchase`, `autonomous_supplier_switch`. `FOR UPDATE` row locks prevent double-execution races (`AUD-01`) and block modifying already-executed approvals (`AUD-03`).
- **SSRF & Prompt Injection:** `validate_outbound_url` rejects non-HTTP(S), embedded creds, metadata IPs, private/loopback/link-local literals, and DNS-resolved private/loopback IPs (`AUD-08`); applied to both `create_source` and `ingest_event`. `analyze_untrusted_text` detects, redacts, and fences untrusted event instructions.
- **CSV Formula Injection:** Neutralized leading `=`, `+`, `-`, `@`, `\t`, `\r` in CSV supplier imports and capped batch size at `1000` rows (`AUD-15`).
- **HTTP Security Headers & Error Envelope:** Added `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`, `Permissions-Policy`, HSTS in production, and global structured JSON error handler (`AUD-11`).
- **Secret Hygiene:** `.env` untracked in git; `git grep` secret scan clean (zero OpenRouter/AWS/private key literals in tracked files). Structlog scrubs password/token/secret/authorization/cookie/api_key/database_url keys.

## Remaining Limitations / Not Installed Locally
- `pip-audit`, `bandit`, `safety`, `trivy`, `semgrep`, and `gitleaks` are not installed locally — recommend adding them to CI.
- In-process auth rate limiter resets on restart and is single-worker; use Redis/Valkey/edge rate limiting before multi-replica production.
- No CSRF double-submit token yet beyond `SameSite=Lax` + CORS origin restriction (acceptable for Phase 0–1; add explicit CSRF token for cross-subdomain deployments).
- PostgreSQL Row-Level Security (RLS) policies remain planned defense-in-depth alongside repository-level `tenant_id` enforcement.
