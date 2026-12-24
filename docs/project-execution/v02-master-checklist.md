# TradeShock v0.2 Master Execution Checklist

Authoritative checklist for the v0.2 Supply Chain Decision Intelligence evolution on branch `feat/v02-supply-chain-intelligence`.

- Status: `[ ]` pending · `[~]` in progress · `[x]` verified complete
- Rule: no item is marked `[x]` without code + test/verification evidence.

## M0 — Baseline & branch
- [x] M0-01 Reconcile audit/UI/hardening branches (all present on `main` `265ed7d`)
- [x] M0-02 Write baseline audit (`docs/project-execution/v02-baseline-audit.md`)
- [x] M0-03 Create branch `feat/v02-supply-chain-intelligence` and this checklist

## M1 — Schema, models, migrations
- [x] M1-01 Migration `0006`: business context tables (customers, commitments, contracts, warehouses)
- [x] M1-02 Migration `0006`: event normalization fields + source connector config/status columns
- [x] M1-03 Migration `0006`: connector runs table
- [x] M1-04 Migration `0006`: evidence documents/chunks + pgvector embedding table
- [x] M1-05 Migration `0006`: monitoring rules, alerts, notifications
- [x] M1-06 Migration `0006`: ML predictions + investigation stage/heartbeat/engine columns
- [x] M1-07 RLS policies for new tenant tables; SQLite test harness updated
- [x] M1-08 Alembic upgrade/downgrade/upgrade verified on real PostgreSQL 16

## M2 — Connector & event intelligence
- [x] M2-01 Pure normalization/dedup/related-event domain logic
- [x] M2-02 Connector interface + synthetic/RSS/GDELT/JSON adapters with SSRF, timeouts, bounded retries
- [x] M2-03 Source sync API with persisted runs/health/errors and event dedup
- [x] M2-04 Event detail + related events endpoints
- [x] M2-05 Unit + PG integration tests

## M3 — Business context, exposure & RAG
- [x] M3-01 Customers/commitments/contracts/warehouses APIs + synthetic seed
- [x] M3-02 Tenant-scoped document ingestion, chunking, deletion, lexical + optional pgvector retrieval
- [x] M3-03 Exposure overview + event exposure explanation with lineage
- [x] M3-04 Investigation evidence retrieval grounded in persisted document chunks
- [x] M3-05 Tests incl. cross-tenant isolation

## M4 — Investigation runtime
- [x] M4-01 Expanded bounded graph stages (precheck, evidence review, contradiction, impact, synthesis, uncertainty)
- [x] M4-02 Persisted stage, heartbeat, engine mode, failure reason; resume/reassess endpoint
- [x] M4-03 Opt-in live LLM mode with citation verification + deterministic fallback
- [x] M4-04 Durable checkpoint resume verified on PostgreSQL

## M5 — Proactive monitoring
- [x] M5-01 Rule domain evaluation (exposure, critical region, shipment delay, inventory safety, new event for investigation)
- [x] M5-02 Monitoring rules/alerts/notifications APIs with dedup, cooldown, ack/resolve
- [x] M5-03 Event-driven evaluation hooks on ingest/sync/reassess + scheduled evaluation endpoint
- [x] M5-04 Tests for dedup, cooldown, tenancy

## M6 — ML predictions
- [x] M6-01 Persisted prediction inference from versioned synthetic model
- [x] M6-02 Prediction API + limitations + `synthetic_validation_only` labelling
- [x] M6-03 Tests

## M7 — Reports
- [x] M7-01 Tenant-scoped report catalog + JSON reports (events, suppliers, exposure, investigations, scenarios, recommendations, monitoring, decisions)
- [x] M7-02 CSV export with formula neutralization + export audit
- [x] M7-03 Tests incl. tenant isolation

## M8 — Frontend (12 surfaces)
- [ ] M8-01 Routed shell: `/`, `/intelligence`, `/investigations`, `/exposure`, `/suppliers`, `/scenarios`, `/decisions`, `/monitoring`, `/reports`, `/models`, `/audit`, `/settings`
- [ ] M8-02 Zod API client for all new endpoints
- [ ] M8-03 Business Exposure, Monitoring & Alerts, Reports, Settings views; updated navigation/labels
- [ ] M8-04 Responsive styles (desktop + mobile, 0 horizontal overflow)
- [ ] M8-05 `pnpm format:check`, lint, typecheck, test, build

## M9 — Verification, docs, delivery
- [ ] M9-01 Full backend gates (ruff, mypy, unit, PG integration/adversarial)
- [ ] M9-02 OpenSpec change proposal(s) validated `--strict --all`
- [ ] M9-03 Required v0.2 docs (architecture, security, operations, testing, reports) + README/release notes
- [ ] M9-04 Live E2E demo + screenshots across 12 surfaces (desktop + mobile) + GIF/video
- [ ] M9-05 Secret scan and final verification report
