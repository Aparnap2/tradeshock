# ADR-0003: PostgreSQL 16, SQLAlchemy 2, and Alembic

- **Status:** Accepted
- **Date:** 2026-12-24

## Context
The PRD freezes PostgreSQL with `pgvector` as the authoritative relational store (pgvector is strictly for retrieval), without locking an ORM or migration tool.

## Decision
- Pin local/CI database image to `pgvector/pgvector:pg16` (conservative maturity, already cached locally).
- Use **SQLAlchemy 2** (`DeclarativeBase`, `Mapped`, `mapped_column`, async/sync engine support) and **Alembic** for reversible migrations.
- Organize Phase 0 tables into `identity`, `audit`, and `observability` schemas with UUID primary keys, explicit `tenant_id` foreign keys, and unique idempotency constraints.

## Consequences
- Full SQL control, strict type annotations, and clean rollback/empty-DB migration verification.
