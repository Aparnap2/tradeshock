# Release Notes — TradeShock v0.1.0 (End-to-End Lifecycle MVP)

## Delivered Capabilities (Phases 0–12)
- **Phase 0:** Monorepo (`uv` + `pnpm`), ADRs `0001`–`0007`, PostgreSQL 16 (`pgvector`), Argon2id auth & RBAC, correlation-ID logging, OTel interface, single-container lifecycle scripts, CI workflow, Mockoon integration mocks.
- **Phase 1:** `business` supply-chain schema, CSV/JSON import with per-row error reporting, normalization, deduplication, entity resolution, data-quality scoring, record versioning, and labelled synthetic dataset generator.
- **Phase 2:** `sources` + `events` schemas, 6-category taxonomy, content-hash deduplication, prompt-injection fencing, SSRF validation, review workflow.
- **Phase 3:** Deterministic exposure mapping (direct/indirect, confidence, explicit missing gaps).
- **Phase 4:** Bounded LangGraph investigation workflow with deterministic pre-checks, mock-LLM synthesis, citation verification, conflict preservation, budgets, and checkpointing.
- **Phase 5:** Deterministic `Decimal` impact & best/base/worst scenario engine (`impact_v1.0.0`) with explicit missingness.
- **Phase 6:** Explainable ranked mitigation recommendations with trade-offs, preconditions, and evidence/calculation lineage.
- **Phase 7:** External policy engine, hard-blocked forbidden autonomous actions, SHA-256 payload-bound approvals with expiry, idempotent dry-run execution, independent verification, and audit trail.
- **Phase 8:** Pure-Python time-aware ML baseline & logistic regression (`synthetic_validation_only`), candidate registry, explicit human promotion gate.
- **Phase 9:** Full navigable Next.js operational workspace backed strictly by live `/api/v1/*` APIs with zero fabricated metrics.
- **Phase 10–12:** Threat model, backup/restore scripts, operational runbook, verified PostgreSQL 16 migrations (`0001 → 0002 → 0003`), Mockoon tests, and OpenSpec strict validation.

## Explicit Constraints & Limitations
- LLM inference is **mocked** (`DeterministicMockLLMProvider` + Mockoon CLI) by default; configure `LLM_BASE_URL`/`LLM_MODEL` to attach Ollama or a hosted OpenAI-compatible provider.
- ML evaluation is **`synthetic_validation_only`** — real historical data is required before claiming real predictive accuracy.
- Temporal, MLflow, Evidently, Grafana/Loki, Sentry, SeaweedFS, Caddy, Kafka, Valkey, gVisor, and Kubernetes remain intentionally deferred.
