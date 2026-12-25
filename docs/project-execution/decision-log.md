# TradeShock Decision Log

| Date | ID | Decision | Rationale | Status |
| --- | --- | --- | --- | --- |
| 2026-12-24 | D-001 | Local Docker uses individual container scripts (`scripts/*.sh`), no mandatory Docker Compose | Machine RAM constraints; CI/production may run concurrent containers | Approved (ADR-0001) |
| 2026-12-24 | D-002 | Standardize on **LangGraph** + Pydantic v2; forbid PydanticAI | Explicit state transitions, conditional edges, interrupts, checkpointing | Approved (ADR-0002) |
| 2026-12-24 | D-003 | SQLAlchemy 2 + Alembic for PostgreSQL persistence & reversible migrations | Mature async/sync typing, explicit SQL control, clean rollback | Approved (ADR-0003) |
| 2026-12-24 | D-004 | Replaceable `IdentityProvider` port; MVP local email/password + Argon2id + hashed sessions | Avoid paid IdP lock-in while preserving strong security & RBAC | Approved (ADR-0004) |
| 2026-12-24 | D-005 | Provider-agnostic OpenAI-compatible LLM & embedding abstraction (Ollama local / hosted cloud) | Zero hardcoded model names; deterministic flows work without paid LLM | Approved (ADR-0005) |
| 2026-12-24 | D-006 | Defer Temporal, MLflow, Evidently, Grafana/Loki, Sentry, SeaweedFS, Caddy, Kafka, Valkey, gVisor, Kubernetes | Avoid premature infrastructure before real operational requirements justify it | Approved (ADR-0006) |
| 2026-12-24 | D-007 | First vertical: supply-chain disruption intelligence (labelled synthetic data + licensed public events) | Coherent end-to-end scope without overclaiming ML accuracy on synthetic data | Approved (ADR-0007) |
| 2026-12-24 | D-008 | Pin PostgreSQL image to `pgvector/pgvector:pg16` (already cached locally); prefer existing Alpine/slim images (`alpine:3.20.3`, `python:3.12-slim`, `mockoon/cli:9.5.0`) | Conservative pg16 maturity + avoid unnecessary image pulls on local disk | Approved |
| 2026-12-24 | D-009 | Default local workflow: host processes for API/web/worker; single PostgreSQL Docker container | Minimizes RAM usage while preserving real PostgreSQL + `pgvector` fidelity | Approved |
| 2026-12-24 | D-010 | Use **Context7 MCP** for library docs verification and **Mockoon** (`mockoon-cli`) for HTTP integration tests | Prevents stale library API usage and enables deterministic offline HTTP integration tests | Approved |
| 2026-12-25 | D-011 | Focus the next milestone on a **Supplier Disruption Response MVP** for US SMB importers/distributors; use stockout risk (7/14/30d) as the first user-facing ML feature | Converges the existing platform on one measurable operational outcome; every new feature must help detect, understand, quantify, or mitigate a supplier disruption | Approved |
