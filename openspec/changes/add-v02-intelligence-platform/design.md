# Design

## Context
v0.1 shipped a manual-ingest lifecycle, 2-node investigation graph, inline
evidence, and an 8-tab single-page UI. v0.2 keeps the modular monolith,
PostgreSQL schemas/RLS pattern, deterministic Decimal core, and shell
architecture; new capability lands as domain modules + API services + route
modules + one migration (`0006`).

## Decisions
- **Connectors**: pure parsers in domain; SSRF-guarded fetch at the API edge
  (redirect re-validation, 2 MB cap, ≤3 attempts). Failures persist runs and
  degrade source health instead of raising.
- **Embeddings**: deterministic signed hash bag-of-words (`hash-bow-v1`,
  384-dim) stored in pgvector. Zero cost/offline; explicitly not neural
  semantics. Retrieval = lexical coverage + cosine over stored vectors.
- **Investigation**: expand the graph in place (6 bounded stages) rather than a
  new runtime; persist progress columns; reassess = same thread + durable
  checkpointer + refreshed exposure/evidence. Live LLM strictly opt-in with
  citation verification and deterministic fallback.
- **Monitoring**: pure rule evaluation in domain; dedup enforced by a unique
  suppression key per cooldown bucket at the DB level.
- **Predictions**: promoted-models-only gate (409 otherwise); weights stored
  in model metrics at training time for exact inference lineage.
- **Frontend**: route-per-surface pages rendering the existing shell with an
  `initialView` prop (each mount revalidates session via cookie). Reuses all
  v0.1 views; adds BusinessExposure, Monitoring, Reports, Models (agent ops +
  predictions), Settings (connectors/RAG/context).
- **Backward compatibility**: all v0.1 paths/statuses/semantics preserved;
  new response fields are additive with defaults.

## Risks
- SQLite returns naive datetimes → domain normalizes to UTC (regression-tested).
- Synthetic feed rotation vs dedup expectations → pinned by tests.
- Scheduled monitoring needs an external ticker; endpoint + hooks provided.
