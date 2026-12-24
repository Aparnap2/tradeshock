# Threat Model & Security Hardening (Phase 10)

| Threat | Surface | Mitigation | Test Evidence |
| --- | --- | --- | --- |
| Cross-tenant data leak | API & DB | Server-side `AuthContext` from session/token; client `X-Tenant-ID` ignored; explicit `tenant_id` filter on all repos | `test_rbac_denial_and_cross_tenant_isolation`, `test_phase1_import_dedup_seed_and_tenant_isolation` |
| Unauthorized consequential action | Actions API / LLM | External policy engine (`policies.py`) hard-blocks payments/autonomous purchases; payload SHA-256 hash bound to human approval + expiry | `test_recommendations_and_policy_guards`, `test_full_end_to_end_event_to_verified_action_lifecycle` |
| Prompt injection in external events | Event ingestion & LLM | `analyze_untrusted_text` detects, redacts, and fences untrusted text; LLM never mutates DB or executes shell | `test_ssrf_and_prompt_injection_guards` |
| SSRF via source connectors | Sources API | `validate_outbound_url` rejects metadata (`169.254.169.254`), private, loopback, link-local, embedded creds, non-HTTP(S) | `test_ssrf_and_prompt_injection_guards`, E2E API test |
| Credential theft / log leakage | Auth & Logs | Argon2id password hashes; SHA-256 hashed opaque sessions; structlog secret scrubbing | `test_auth_register_login_me_logout_and_audit_trail` |
| Duplicate event/action effects | Ingestion & Actions | Event content-hash fingerprint + `(tenant_id, idempotency_key)` uniqueness | `test_full_end_to_end_event_to_verified_action_lifecycle` |
| Fabricated LLM citations | Investigations | `verify_claim_citations` drops claims referencing nonexistent evidence IDs | `test_investigation_graph_and_citation_verification` |
