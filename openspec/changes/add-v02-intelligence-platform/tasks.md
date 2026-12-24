# Tasks

## M2 Connector & event intelligence
- [x] Pure normalization/dedup/related-event domain logic
- [x] Connector adapters (synthetic/RSS/GDELT/JSON) with SSRF guard, timeouts, bounded retries, redirect re-validation
- [x] Source sync API with persisted runs/health/errors and event dedup
- [x] Event detail + related events endpoints

## M3 Business context, exposure & RAG
- [x] Customers/commitments/contracts/warehouses APIs + synthetic intelligence seed
- [x] Document ingestion/chunking/deletion with lexical + pgvector retrieval
- [x] Exposure overview + event exposure explanation with lineage
- [x] Investigation evidence grounded in persisted document chunks

## M4 Investigation runtime
- [x] Expanded bounded 6-stage graph
- [x] Persisted stage/heartbeat/engine mode/failure reason; reassess endpoint
- [x] Opt-in live LLM with citation verification + deterministic fallback
- [x] Durable checkpoint resume verified on PostgreSQL

## M5 Proactive monitoring
- [x] Rule evaluation (5 types), alerts/notifications APIs, dedup + cooldown
- [x] Evaluation hooks on ingest/sync/reassess + evaluation endpoint

## M6 ML predictions
- [x] Persisted predictions from promoted synthetic model versions with limitations

## M7 Reports
- [x] Report catalog + JSON reports + audited CSV export with formula neutralization

## M8 Frontend
- [x] 12 routed surfaces with real backend integration
- [x] Zod client for all new endpoints; responsive (0px mobile overflow measured)

## M9 Verification & docs
- [x] Backend gates, PG16 integration + adversarial suites, web gates, Playwright E2E
- [x] v0.2 documentation set + README gallery with live screenshots
