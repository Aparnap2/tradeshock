# v0.3 Design — Single Real-World Scenario Engine

## Baseline
- Branch: `feat/v03-real-world-intelligence` (off v0.2 `91a82e8`).
- Modular monolith retained: FastAPI API, domain package, SQLAlchemy/Alembic,
  PostgreSQL 16 + pgvector, LangGraph checkpointer, Next.js web shell.
- Worker: Python module CLI in `apps/api` for due connector polls and action
  dispatch recovery (no new broker dependency).

## Product definition
TradeShock is a practical supply-chain disruption intelligence and response
product, not a generic supply-chain dashboard, an autonomous agent framework,
or an enterprise architecture experiment. Core promise: *Know what changed,
what it affects, what it might cost, and what to do next.*

Six capabilities:
1. Monitor — geopolitical developments, trade restrictions, maritime
   disruptions, weather events, supplier-related news (event-driven ingestion).
2. Understand exposure — connect events to suppliers, purchase orders,
   products, warehouses, contracts, dependencies (contextual data
   intelligence).
3. Investigate — RAG, bounded agentic reasoning, external sources (agentic
   AI + persistent workflows).
4. Predict — disruption probability, financial exposure, potential delays,
   alternative scenarios (scoped ML pipeline).
5. Recommend and respond — mitigation options, cost comparison, request
   approval, execute permitted actions (human-in-the-loop).
6. Learn and improve — track outcomes, prediction quality, false alerts,
   investigation effectiveness (feedback and evaluation).

## Architecture scope (keep / drop)
Keep:
- PostgreSQL + pgvector (one primary data platform)
- LangGraph (persistent, bounded investigations)
- Scikit-learn ML pipeline (reproducible training)
- Docker sandbox (isolated, resource-limited; scoped to CSV/XLSX/document
  parsing, untrusted external file processing, feature extraction, ML
  training/evaluation, reproducible scenario sims)
- RAG (real embeddings, citations, provenance)
- Event scheduler (PostgreSQL-backed initially)
- Outbox and retries (reliable external actions)

Drop for this stage:
- Kubernetes (not needed)
- Microservices (keep a modular monolith)
- Redis/Kafka (only when measured load justifies)
- Dedicated MLflow infrastructure (start with filesystem/object-storage
  artifacts and DB metadata)

## ML pipeline scope
Three prediction problems:
- Disruption classification: probability an event causes supply disruption
  (prioritize events).
- Supplier risk prediction: likelihood of supplier-related delay (early
  warning).
- Lead-time prediction: expected delivery delay (inventory and procurement
  planning).

Pipeline: dataset ingestion and validation, feature engineering, time-aware
train/validation/test split, baseline, candidate training, evaluation and
calibration, model artifact registration, human promotion, versioned
prediction with version and feature provenance, monitoring and retraining.

Synthetic data is for testing infrastructure only; no synthetic-data accuracy
claims are made.

## Feature gating
Features are gated by the score
\( S = 0.35B + 0.25R + 0.20U + 0.20E \) with each factor scored 0–10; a
feature generally requires \( S \geq 7 \) unless it is security-critical.

## Data model (migration 0007, reversible)
1. `events.event_corroborations` — independent observation records:
   `(tenant_id, event_id, source_key)` unique; stores source id, domain,
   url, observed title, observed_at, reliability, similarity, match kind.
   RLS enabled.
2. `events.events` — add `corroboration_status` (default `single_source`),
   `independent_source_count` (default 1), `corroboration_score` numeric(5,4).
3. `sources.event_sources` — add `poll_interval_seconds`, `next_poll_at`,
   `poll_lease_owner`, `poll_lease_expires_at`; index `(status, next_poll_at)`.
4. `sources.connector_runs` — add `trigger_mode` (manual/scheduled),
   `corroborated_count`.
5. `evidence.documents` — add `embedding_model` (default `hash-bow-v1`).
6. `actions.action_dispatches` — outbox keyed `(tenant_id, idempotency_key)`
   unique, FK to `action_requests`, target_url, payload_hash, status,
   attempts, lease fields, receipt_id, response json, last_error, timestamps.
   RLS enabled.

## Corroboration
- `source_key`: independent publication domain (lowercased host without
  `www.`) when a URL exists; else `source:<source_id>`; else
  `manual:<content-prefix>`. Two records from the same domain count once.
- Matching: exact fingerprint first; otherwise deterministic near-duplicate
  candidate scoring over normalized title/body token Jaccard plus shared
  ports/countries, bounded to recent events; same-source repeats increment
  `duplicate_count`, new independent keys add a corroboration row and update
  independent count/score/status.
- Score: `1 - Π(1 - reliability_i)` over independent observations (quantized
  0.0001); status `corroborated` when independent count ≥ 2.

## Semantic embeddings
- Backend interface with three implementations:
  - `HashEmbeddingBackend` (`hash-bow-v1`, 384-dim, deterministic tests),
  - `LocalFastEmbedBackend` (`bge-small-en-v1.5`, 384-dim, ONNX CPU via
    fastembed, model cached locally, inference in a thread),
  - provider OpenAI-compatible embeddings when explicitly configured.
- `EMBEDDING_BACKEND` setting: default `local`; unit tests use `hash`; PG
  integration exercises `local`.
- Chunk embeddings stored in `evidence.chunk_embeddings` with the active
  model name; search/retrieval only uses matching-model vectors and lazily
  backfills/re-embeds stale chunks; `python -m
  tradeshock_api.reindex_embeddings` rebuilds all tenant chunks.
- Hybrid ranking remains lexical + vector, with vector weights using the real
  semantic query embedding.

## Scheduled polling and recovery
- Connector sync logic extracted from the route into a shared async service
  returning the existing response contract; route and scheduler share it.
- Scheduler claims due sources (active, poll interval set, `next_poll_at` due,
  lease absent/expired) using `SELECT … FOR UPDATE SKIP LOCKED` on PostgreSQL,
  stamps a lease, runs sync with `trigger_mode=scheduled`, sets
  `next_poll_at = now + interval`, clears lease.
- If a claimed source has a prior `running` connector run left by a crashed
  worker (older than lease), the scheduler marks it `failed` with
  `worker_interrupted` evidence before syncing; duplicate-safe event
  fingerprints prevent duplicates on redelivery.
- CLI `python -m tradeshock_api.scheduler --once|--loop` also runs stale action
  dispatch recovery.

## Governed action dispatch
- Config: `ACTION_DISPATCH_ENABLED` (default false) and fixed
  `ACTION_RECEIVER_BASE_URL`; disabled dispatch fails closed with 409.
- Dry-run execution remains local (`dry_run_sandbox`) with hash verification.
- Live execution requires approved status, unexpired approval, and payload
  equal to the approved hash; creates/loads one dispatch row by idempotency
  key (unique DB constraint), POSTs to the configured receiver with
  `Idempotency-Key`, retries ≤3 on transient failures, validates receipt echo,
  then GETs the stored delivery back and verifies receipt id and payload hash
  before marking the action `executed`/`verified`. Failures mark
  `failed` with `last_error` and audit.
- Controlled receiver: FastAPI module with SQLite persistence, POST
  `/deliveries` (idempotent; 409 on same key different hash), GET
  `/deliveries/{key}`, health endpoint. Runnable via `python -m
  tradeshock_api.action_receiver`.
- Recovery re-dispatches stale pending/sent dispatches using stored payload
  and approval checks; receiver idempotency prevents duplicate side effects.

## Live LLM grounding
- Keep opt-in `AGENT_LIVE_LLM_ENABLED`; use provider chain from settings;
  verify every cited evidence ID exists and reject missing/fabricated
  citations, falling back to deterministic `MOCK_LLM`; persist usage.
- Live proof runs exactly one investigation call within a hard operator budget
  of ≤10 calls; results recorded with actual engine_mode/provider usage.

## Truth tiers
- Implemented: code + unit tests.
- Verified: automated/API tests including PG16.
- Operationally proven: exercised against real external feeds/model/provider/
  HTTP receiver/PostgreSQL with persisted evidence. Internal business context
  remains synthetic-labelled fixtures; no real supplier is contacted.
