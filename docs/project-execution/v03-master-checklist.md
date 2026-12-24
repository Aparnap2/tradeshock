# TradeShock v0.3 — Real-World Intelligence Engine Checklist

Branch: `feat/v03-real-world-intelligence` (off `feat/v02-supply-chain-intelligence` @ `91a82e8`)
Baseline: v0.2 remains the development baseline; `main` untouched.
Status: `[ ]` pending · `[~]` in progress · `[x]` verified complete

## Goal
Prove one complete real-world supply-chain scenario end-to-end with persisted,
traceable evidence:
real external feed detection → independent cross-source corroboration →
semantic retrieval over tenant documents → grounded investigation (live LLM
exercised within a small budget) → exposure/scenario/recommendation → explicit
human approval → governed HTTP action dispatch to a controlled receiver →
independent read-back verification → audit trail.

Honesty boundary: internal tenant suppliers/contracts/POs remain clearly
labelled synthetic fixtures mapped to the real event's geography. External
feeds, semantic embeddings, one live LLM call, real HTTP dispatch to the
controlled receiver, PostgreSQL RLS, worker recovery, and backup/restore are
real and exercised.

## Product definition & architecture scope
- [x] Product vision: Supply Chain Disruption Intelligence & Response (not a generic supply-chain dashboard, autonomous agent framework, or enterprise architecture experiment)
- [x] Six capabilities defined: Monitor, Understand exposure, Investigate, Predict, Recommend and respond, Learn and improve
- [x] Architecture keep/drop decisions: keep PostgreSQL+pgvector, LangGraph, scikit-learn ML pipeline, scoped Docker sandbox, RAG with real embeddings/citations/provenance, PostgreSQL-backed event scheduler, outbox/retries; drop Kubernetes, microservices, Redis/Kafka, dedicated MLflow infrastructure

## M0 Baseline & proposal
- [x] Branch `feat/v03-real-world-intelligence` created off v0.2 head
- [x] Pre-flight architecture inspection (connectors, RAG, runtime, lifecycle, RLS, worker)
- [x] OpenSpec change `add-v03-real-world-intelligence` drafted and validated
- [x] Feasibility probes: PG16 up, HF/model download, provider network, fastembed install

## M1 Schema 0007 + RLS
- [x] Migration 0007: corroborations table, event corroboration columns, source polling/lease columns, connector run trigger/corroborated counts, document embedding_model, action_dispatches table
- [x] ORM models + SQLite helper registration
- [x] RLS policies on all new tenant tables
- [x] PG16 upgrade/downgrade/upgrade verification

## M2 Semantic embeddings
- [x] Local fastembed backend (`bge-small-en-v1.5`, 384-dim) + hash fallback + provider option
- [x] pgvector ingestion/search uses active model; lazy backfill + reindex CLI
- [x] Domain retrieval supports precomputed query embedding
- [x] Unit tests (fake embedder) + PG16 integration test with real model

## M3 Cross-source corroboration & reliability
- [x] Source-key by independent publication domain / source id
- [x] Near-duplicate clustering + corroboration rows + confidence score/status
- [x] Corroboration API (event detail + endpoint) and contract updates
- [x] Unit + PG tests

## M4 Scheduled polling worker + crash recovery
- [x] Shared connector sync service (route + scheduler)
- [x] Due-source leasing (`FOR UPDATE SKIP LOCKED` on PG), next_poll_at, worker loop CLI
- [x] Stale running-run recovery on lease expiry
- [x] Unit + PG concurrency/recovery tests

## M5 Live grounded investigation
- [x] Verify live provider path with citation verification + bounded real call budget
- [x] Unit tests for accepted/fabricated/error paths + usage persistence
- [x] Record real usage evidence

## M6 Governed action dispatch + verification
- [x] Action dispatch outbox model with idempotency key, leases, receipts
- [x] HTTP adapter with retries, fixed configured receiver URL, payload-hash checks
- [x] Read-back verification; dry-run path preserved; approval binding preserved
- [x] Controlled receiver module (persistent SQLite, idempotent POST, read-back GET)
- [x] Recovery path for stale pending/sent dispatches
- [x] Unit + PG + concurrency tests

## M7 Hardening
- [x] RLS verification for new tables under non-owner role
- [x] Concurrency/load tests (scheduler claim, duplicate execute, ingest race)
- [x] Dependency vulnerability scans (Python + Node) recorded
- [x] Backup → restore drill on scratch database + script + evidence

## M8 Live end-to-end scenario + product surfaces
- [x] Real public feed sources (GDELT + RSS) configured and polled live (SSRF guard outcome recorded honestly)
- [x] One full scenario run with real embeddings, one live LLM call, real HTTP dispatch/read-back
- [x] Evidence JSON archive committed under `docs/project-execution/`
- [x] Frontend surfaces show corroboration, polling config, dispatch receipt/verification; web gates green

## M9 Docs & final verification
- [x] v0.3 implementation + verification reports with capability truth tiers
- [x] Runbook/known-limitations/README/OpenSpec updated and validated `--strict --all`
- [x] Full backend gates (ruff, format, mypy strict, pytest + PG16, adversarial, coverage)
- [x] Full web gates green
- [x] Commits pushed (no main push, no force)
