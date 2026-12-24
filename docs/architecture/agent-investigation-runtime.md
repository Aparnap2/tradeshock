# Agent Investigation Runtime

Graph (`packages/agent-runtime/.../investigation_graph.py`), compiled by
`build_investigation_graph` with either `PostgresCheckpointSaver` (PostgreSQL
URLs) or in-memory saver (SQLite/tests):

`precheck → evidence_review → contradiction_check → impact_scoping → synthesize → uncertainty_review`

- **precheck**: zero matched suppliers short-circuits to `closed_no_exposure` (LLM skipped, confidence 0.90).
- **evidence/contradiction/impact**: deterministic staging over persisted evidence IDs, conflict flags, supplier/PO counts.
- **synthesize**: mock summary (`[MOCK_LLM] ...`) with confidence 0.82 (0.62 with conflicts, 0.35 without evidence).
- **uncertainty_review**: final status `decision_ready` when evidence exists, else `needs_more_evidence`.

## Persisted progress
Investigation rows carry `stage`, `heartbeat_at`, `engine_mode`, `failure_reason`
(migration `0006`). Create commits a durable `running` stage before graph
execution; failures persist `failed` + reason + audit instead of vanishing.

## Reassessment & resume
`POST /investigations/{id}/reassess` reloads the event, recomputes exposure,
tops up document citations (deduplicated by document+chunk), re-runs the graph
on the same `thread_id` — with PostgreSQL the checkpointer reports the prior
tuple, giving `resumed_from_checkpoint=true` — then re-evaluates monitoring and
audits the reassessment. Verified live on PostgreSQL 16
(`tests/integration/test_v02_postgres.py`).

## Live LLM (opt-in)
`AGENT_LIVE_LLM_ENABLED=false` (default) → `MOCK_LLM`. When enabled and a
provider is configured, the synthesizer sends sanitized, bracketed evidence
excerpts with strict citation instructions; the structured reply is validated
by `verify_claim_citations`. Any rejection/failure falls back to the
deterministic summary with `LIVE_LLM_FALLBACK_MOCK` + `failure_reason`, and
provider usage is recorded via `UsageRepository`. Token budget is enforced by
the provider layer (`BudgetExceededError` also falls back, never crashes).

## RAG grounding
Before synthesis, the event body is ingested as an `event_report` document and
up to 2 additional tenant document chunks (lexical + hash-bow-v1 retrieval,
score ≥ threshold) are attached as `document_chunk` evidence with
`retrieval_score` and `verification_status=verified`.
