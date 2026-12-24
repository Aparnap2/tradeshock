# TradeShock Architecture Overview (Phase 0 Baseline)

## Core Lifecycle
`Event → Business context → Exposure mapping → Investigation → Evidence → Impact calculation → Scenario analysis → Recommendation → Human approval → Controlled execution → Independent verification`

## Dependency Boundaries
```mermaid
flowchart TD
    Web["apps/web (Next.js + TS strict)"] -->|Typed OpenAPI Client| API["apps/api (FastAPI)"]
    API --> Contracts["packages/contracts (Pydantic v2)"]
    API --> Domain["packages/domain (pure ports & types)"]
    API --> DB["packages/database (SQLAlchemy 2 + Alembic)"]
    API --> Runtime["packages/agent-runtime (LangGraph + LLM port)"]
    DB --> Domain
    Runtime --> Domain
    Runtime --> Contracts
    DB --> PG[("PostgreSQL 16 + pgvector")]
    Runtime -.->|OpenAI-compatible HTTP| LLM["Ollama / Hosted / Mockoon"]
```

- `packages/domain` has **zero** framework, DB, or LLM dependencies.
- `packages/contracts` depends only on `pydantic` and stdlib.
- `packages/database` owns SQLAlchemy 2 models, tenant-scoped repositories, and Alembic migrations.
- `packages/agent-runtime` owns LangGraph graphs, checkpointing ports, and provider-agnostic LLM/embedding adapters.
- `apps/api` composes the packages into versioned `/api/v1/*` endpoints.
- `apps/web` consumes the API strictly via typed contracts with zero fabricated metrics.

## PostgreSQL Schemas (Phase 0)
- `identity`: `tenants`, `users`, `memberships`, `sessions`
- `audit`: `audit_events`
- `observability`: `idempotency_keys`, `usage_records`
- Extension: `vector` (`pgvector`)

Future phases add `business`, `sources`, `events`, `context`, `investigations`, `evidence`, `analytics`, `ml`, `scenarios`, `policies`, and `actions`.
