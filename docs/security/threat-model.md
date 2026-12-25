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

## v0.2 additions

| Threat | Surface | Mitigation | Test Evidence |
| --- | --- | --- | --- |
| SSRF via redirects / oversized feeds | Connector fetch | Every redirect target re-validated; 2 MB cap; ≤3 attempts; timeouts | `test_fetch_url_text_rejects_ssrf_and_bounds_payload`, `test_fetch_url_text_follows_validated_redirect` |
| XXE in RSS feeds | RSS parser | DTD/ENTITY declarations rejected before XML parse | `test_parse_rss_feed_and_dtd_rejection` |
| Alert storms | Monitoring | Dedup keys + unique suppression key per cooldown bucket + recent-alert query | `test_monitoring_ml_reports_and_reassess_end_to_end` (second evaluate triggers 0) |
| Cross-tenant RAG leakage | Documents/pgvector | Per-tenant chunk load, tenant-filtered embedding queries, 404 on foreign delete | `test_context_seed_documents_search_exposure_and_tenancy` |
| Fabricated live-LLM claims | Investigation synthesis | Citation verification with deterministic fallback; engine mode + failure reason persisted | `test_investigation_graph_and_citation_verification`, PG resume test |
| CSV formula injection | Report export | Leading `= + - @` cells apostrophe-prefixed; export audited | `test_render_csv_neutralizes_formula_cells` + API CSV assertion |
| Unpromoted model misuse | Predictions API | 409 unless model status = promoted; scope labelled `synthetic_validation_only` | `test_monitoring_ml_reports_and_reassess_end_to_end` |
| LangGraph checkpoint loss | Investigation runtime | Durable PostgreSQL checkpointer; reassess resumes same thread | `tests/integration/test_v02_postgres.py` (real PG16) |
