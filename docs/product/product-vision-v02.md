# TradeShock v0.2 Product Vision

**Tagline:** From external signals to verified business action.

## The shift from v0.1 to v0.2
v0.1 proved a single manual lifecycle: ingest one event by hand, map exposure,
run a bounded investigation, recommend, approve, execute, verify. v0.2 turns
that into a **proactive, event-driven supply-chain decision intelligence
platform** with the full loop:

`SENSE → UNDERSTAND → INVESTIGATE → PREDICT → SIMULATE → RECOMMEND → APPROVE → EXECUTE → VERIFY → MONITOR → LEARN`

## What v0.2 adds
- **Sense** — connector framework (RSS / JSON / GDELT / synthetic) with SSRF-guarded fetching, persisted runs, source health, deterministic normalization and related-event grouping.
- **Understand** — business context engine: customers, commitments, supplier contracts, warehouses; deterministic exposure overview and per-event explanation with lineage.
- **Investigate** — staged bounded LangGraph runtime with durable PostgreSQL checkpoints, grounded document (RAG) citations, persisted stage/heartbeat, reassessment, and opt-in live LLM with citation-verified fallback to deterministic `MOCK_LLM`.
- **Predict** — persisted predictions from promoted model versions, always labelled `synthetic_validation_only` until real operational data trains them.
- **Simulate / Recommend / Approve / Execute / Verify** — unchanged v0.1 deterministic core (Decimal impact engine, best/base/worst scenarios, ranked mitigations, payload-bound approvals, dry-run/controlled execution, hash verification).
- **Monitor** — proactive rules (exposure, critical region, shipment delay, inventory safety, new severe event) with dedup, cooldown, alerts, acknowledgement/resolution, in-app notifications.
- **Learn / govern** — 8 tenant reports (JSON + audited CSV), full audit trail, usage accounting.

## Non-goals (explicit)
- No autonomous consequential writes: payments remain hard-blocked; every consequential action requires payload-bound human approval.
- No fabricated metrics: synthetic data is flagged everywhere; ML never claims real predictive accuracy.
- No network LLM dependency in tests or default runtime: `AGENT_LIVE_LLM_ENABLED=false` by default.
- Email delivery is recorded as `skipped` until an SMTP/provider integration is configured.

## Twelve surfaces
Command Center · Global Intelligence · Investigations · Business Exposure ·
Suppliers · Scenarios & Forecasts · Decision Workspace · Monitoring & Alerts ·
Reports · Models & Evaluation · Audit & Governance · Settings.
