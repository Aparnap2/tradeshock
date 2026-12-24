# Tenant Isolation (v0.2)

Isolation is defence-in-depth, unchanged in principle from v0.1 and extended
to every `0006` table:

1. **Authentication**: Argon2id passwords, SHA-256 opaque sessions, short-lived
   HMAC bearer tokens; membership/role re-resolved per request.
2. **Service layer**: every route and service query filters `tenant_id = ctx.tenant_id`;
   cross-tenant IDs return 404 (not 403) to avoid existence leaks. Covered by
   unit tests for events, documents, predictions, alerts, reports, reassessment.
3. **Database RLS**: fail-closed policies on all tenant tables including the 12
   new `0006` tables (customers, commitments, contracts, warehouses, connector
   runs, documents, chunks, embeddings, rules, alerts, notifications,
   predictions), keyed on the transaction-local `app.tenant_id` GUC
   (`nullif(current_setting(...),'')::uuid` → zero rows when unset).
4. **Vector store**: `evidence.chunk_embeddings.tenant_id` written and queried
   per tenant; retrieval loads only the requesting tenant's chunks.
5. **RBAC**: viewer read-only; analyst writes/syncs/evaluates/exports;
   admin seeds context/triggers monitoring config; owner promotes models.
   Auth rate limiting is DB-backed (survives restarts).
6. **Untrusted content**: connector bodies and documents are sanitized
   (control chars, HTML, injection patterns redacted + flagged) before storage
   display and before any LLM use; excerpts are length-bounded.

Verified by: cross-tenant assertions in `tests/unit/test_v02_intelligence.py`,
PostgreSQL adversarial suite (`tests/adversarial/`), and the pre-existing
RLS/qualification suites.
