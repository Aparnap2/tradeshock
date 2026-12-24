# Tasks

## M0 Baseline & proposal
- [x] Baseline checklist + OpenSpec change validated

## M1 Schema 0007 + RLS
- [x] Migration 0007 (corroborations, event fields, polling/leases, run provenance, document embedding model, action dispatches)
- [x] ORM models + SQLite registration; RLS on new tables
- [x] PG16 upgrade/downgrade/upgrade

## M2 Semantic embeddings
- [x] fastembed local backend + hash/provider backends + settings
- [x] pgvector ingest/search active model, lazy backfill, reindex CLI
- [x] Unit + PG16 real-model integration tests

## M3 Cross-source corroboration & reliability
- [x] Source-key independence + near-duplicate clustering + confidence/status
- [x] Corroboration persistence in sync/ingest + API contracts/endpoints
- [x] Unit + PG tests

## M4 Scheduled polling worker & recovery
- [x] Shared connector sync service
- [x] Due-source lease scheduler CLI + stale-run recovery
- [x] Unit + PG concurrency/recovery tests

## M5 Live grounded investigation
- [x] Grounded live LLM path verified (citation rejection/fallback/usage tests)
- [x] One bounded real provider call recorded with usage

## M6 Governed action dispatch & verification
- [x] Dispatch outbox + HTTP adapter + read-back verification + recovery
- [x] Controlled receiver with persistent idempotent store
- [x] Unit + PG + concurrent execution tests

## M7 Hardening
- [x] RLS verification for new tables (non-owner role)
- [x] Concurrency/load tests on PG16
- [x] Dependency vulnerability scans recorded
- [x] Backup → restore drill on scratch DB with script/evidence

## M8 Live scenario & product
- [x] Real GDELT/RSS polling live, corroborated event selected (SSRF outcome recorded honestly)
- [x] Full scenario run (seed context → investigation live LLM → recommendation → approval → dispatch → read-back) with JSON evidence
- [x] Frontend surfaces updated (corroboration, polling, dispatch receipt) + web gates

## M9 Docs & verification
- [ ] Implementation/verification reports with truth tiers
- [ ] Runbook/limitations/README/OpenSpec validated
- [ ] Full gates green, commits pushed
