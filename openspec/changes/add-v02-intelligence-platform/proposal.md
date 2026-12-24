# Change: Add v0.2 Supply Chain Decision Intelligence Platform

## Why
TradeShock v0.1 proved the event-to-verified-action lifecycle with manual
event ingest, inline evidence, and a 2-node investigation graph. It lacked
the proactive, event-driven capabilities that make it a decision
intelligence platform: external connectors, persisted business context,
tenant document intelligence (RAG), a staged durable investigation runtime,
proactive monitoring, persisted ML predictions, governed reporting, and a
routed 12-surface workspace.

## What Changes
- **Connectors & event intelligence**: RSS/JSON/GDELT/synthetic adapters behind an SSRF-guarded, bounded HTTP fetch layer; persisted connector runs and source health; deterministic normalization (title, language, reliability, extraction metadata); related-event grouping; event detail endpoint.
- **Business context & exposure**: customers, customer commitments, supplier contracts, warehouses APIs; tenant exposure overview and per-event explanation with lineage (suppliers, contracts, POs, commitments, gaps).
- **Tenant RAG**: document ingestion with deterministic chunking, content-hash idempotency, lexical + `hash-bow-v1` embedding retrieval stored in PostgreSQL/pgvector; grounded document-citation evidence in investigations.
- **Investigation runtime**: expanded bounded 6-stage LangGraph (precheck, evidence review, contradiction check, impact scoping, synthesis, uncertainty review); persisted stage/heartbeat/engine mode/failure reason; reassess endpoint resuming from durable PostgreSQL checkpoints; opt-in live LLM (`AGENT_LIVE_LLM_ENABLED`, default off) with mandatory citation verification and deterministic `MOCK_LLM` fallback.
- **Proactive monitoring**: 5 deterministic rule types provisioned per tenant; alert dedup + cooldown suppression; in-app notifications (email recorded as skipped when unconfigured); evaluation hooks on ingest/sync/reassess plus a scheduled evaluation endpoint.
- **ML predictions**: persisted predictions from promoted model versions only, labelled `synthetic_validation_only` with limitations and feature lineage; no autonomous actions.
- **Reports**: 8-report tenant catalog with JSON generation and audited, formula-injection-neutralized CSV export.
- **Frontend**: 12 routed surfaces (`/`, `/intelligence`, `/investigations`, `/exposure`, `/suppliers`, `/scenarios`, `/decisions`, `/monitoring`, `/reports`, `/models`, `/audit`, `/settings`) with Zod-validated API clients for all new endpoints.

## Impact
- Affected specs: `event-intelligence`, `agent-runtime`, `ml-pipeline`, `operational-workspace`, `web-shell`.
- New migration `0006_v02_intelligence_platform` (business context, connector runs, documents/chunks + pgvector embeddings, monitoring rules/alerts/notifications, ML predictions, investigation progress columns) with RLS on all new tenant tables; upgrade/downgrade verified on PostgreSQL 16.
- All v0.1 endpoints, statuses, and investigation semantics remain backward compatible (`decision_ready` / `closed_no_exposure`, `[MOCK_LLM]` summaries in mock mode, 4 ranked recommendations).
- No real LLM calls in tests; live LLM remains opt-in and disabled by default.
