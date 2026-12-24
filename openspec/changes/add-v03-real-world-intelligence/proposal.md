# Change: Add v0.3 Real-World Intelligence Engine

## Why
v0.2 proved the architecture (events, business context, RAG, staged
investigation, monitoring, reports, governed approvals) but most external
inputs and side effects were fixtures or simulated: hash-bow "embeddings",
endpoint-triggered connector syncs, single-source events, and a recorded
`controlled_mock_dispatch` execution step. The next milestone is one complete
scenario that works end-to-end against real external data and real failure
conditions, with honest separation between implemented, verified, and
operationally proven.

## What Changes
- **Real feeds & corroboration**: public GDELT/RSS feeds remain adapters but
  gain cross-source corroboration records keyed by independent publication
  domain or source, deterministic near-duplicate clustering, reliability-
  weighted confidence scoring, and `corroboration_status` on events.
- **Reliable scheduled polling**: extract connector sync into a shared service;
  add per-source poll intervals, `next_poll_at`, lease columns, a worker loop
  (`python -m tradeshock_api.scheduler`) that claims due sources with
  `FOR UPDATE SKIP LOCKED`, and stale-run recovery when a worker's lease
  expires after a crash.
- **Semantic embeddings**: replace the default hash-bow embeddings with a real
  local ONNX semantic model (`BAAI/bge-small-en-v1.5`, 384-dim) via a backend
  abstraction; keep `hash-bow-v1` for deterministic tests; add lazy backfill
  and a reindex CLI. Documents record their embedding model.
- **Grounded live investigation**: retain opt-in live LLM (default off), verify
  claims against stored evidence IDs, persist usage, and exercise the live path
  once within a bounded budget using existing operator keys.
- **Governed action dispatch & verification**: replace mock dispatch with an
  idempotent HTTP action outbox targeting an operator-configured receiver,
  approval-bound payload hashes, retry/backoff, persisted receipts, independent
  read-back verification, and stale-dispatch recovery. Ship a controlled
  receiver (persistent idempotent store) for operational proof; no real
  supplier is contacted.
- **Production hardening**: RLS policies for all new tenant tables verified
  under a non-owner role, concurrency/recovery tests on PostgreSQL 16,
  dependency vulnerability scans, and an executable backup→restore drill on a
  scratch database.
- **Product surfaces**: show corroboration sources/status, source polling
  configuration, and action dispatch receipt/verification state in the
  existing routed views.

## Impact
- Affected specs: `event-intelligence`, `agent-runtime`, `operational-workspace`,
  `web-shell`, and new `production-hardening`.
- New reversible migration `0007_v03_real_world_engine`.
- Backward compatible: existing v0.2 endpoints/statuses/defaults retained;
  `embedding_backend` defaults to `local` for the application and unit tests
  explicitly pin `hash` for offline determinism; live LLM remains opt-in and
  off by default; action dispatch requires explicit configuration and approval.
- Internal tenant supplier/contract data remains labelled synthetic fixtures;
  external feeds, semantic model inference, live LLM call, HTTP dispatch,
  RLS, and recovery are exercised for real.
