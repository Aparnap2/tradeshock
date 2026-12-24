# TradeShock v0.2 System Architecture

Event-driven modular monolith (unchanged from v0.1): one FastAPI service,
one PostgreSQL 16 + pgvector database, one Next.js web app. New capability is
added as domain modules + API services + route modules, not new services.

```
Web (Next.js, 12 routed surfaces, Zod client)
  └─ /api/v1 (FastAPI, correlation IDs, RBAC, audit)
       ├─ routes_lifecycle   events/exposure/investigations/scenarios/actions/models/audit
       ├─ routes_connectors  source sync/runs, event detail/related
       ├─ routes_context     customers/commitments/contracts/warehouses/documents/exposure explain/seed
       ├─ routes_monitoring  rules/alerts/notifications/evaluate
       ├─ routes_ml          predictions
       ├─ routes_reports     catalog/JSON/CSV
       └─ routes_supply_chain suppliers/SKUs/POs/inventory/shipments/imports
PostgreSQL schemas: identity · business · sources · events · investigations ·
  evidence · scenarios · recommendations · actions · ml · monitoring ·
  audit · observability
```

## Invariants preserved from v0.1
- Deterministic Decimal impact engine; LLMs never compute authoritative numbers.
- Investigation statuses `decision_ready` / `closed_no_exposure`; `[MOCK_LLM]` summaries in mock mode.
- Payload-bound approvals with expiry; executed actions verified by hash.
- Tenant isolation: every query scoped by `tenant_id`; RLS policies on all tenant tables (migration `0006`); service-layer checks everywhere.
- Untrusted external text is sanitized/fenced before any LLM use; citations must reference persisted evidence IDs.

## Data flow (one pass)
Connector/manual event → normalize + fingerprint dedup → monitoring evaluation →
exposure mapping (+ explanation lineage) → staged investigation (persisted
evidence + RAG document citations) → impact/scenario snapshot → ranked
recommendations → approval → execution → verification → monitoring/reporting.
