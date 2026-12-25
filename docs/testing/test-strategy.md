# Test Strategy (v0.2)

Phases (one per task, per repo testing protocol):

1. **Unit (no network/containers)** — domain parsers, normalization, related
   events, chunking/embeddings/retrieval, monitoring rules, CSV neutralization;
   API tests over in-memory SQLite (`schema_translate_map` flattens all 13
   schemas) with `ASGITransport`. External HTTP mocked with `httpx.MockTransport`.
2. **Integration (real PostgreSQL 16 + pgvector)** — gated by
   `TEST_POSTGRES_URL`: Alembic roundtrip, pgvector embedding persistence
   (384 dims, `hash-bow-v1`), durable LangGraph checkpoint + reassess-resume,
   concurrency/race adversarial suites.
3. **Contract** — Mockoon OpenAI-compatible fixtures for provider layer
   (`tests/integration/test_mockoon_and_migrations.py`).
4. **Web** — Vitest (jsdom) shell tests; Playwright E2E smoke + 12-route
   coverage; production build typechecks all routes.
5. **Evals** — synthetic ML experiment labelled `synthetic_validation_only`;
   never in the dev loop as accuracy claims.

## Gates (run before merge)
```bash
uv run --no-sync ruff check packages apps tests
uv run --no-sync ruff format --check packages apps tests
uv run --no-sync mypy packages apps/api/src
uv run --no-sync pytest tests/unit -q
TEST_POSTGRES_URL=postgresql+psycopg://... uv run --no-sync pytest tests/integration tests/adversarial -q
pnpm format:check && pnpm lint:web && pnpm typecheck:web && pnpm test:web && pnpm build:web
openspec validate --strict --all
```

## Honesty rules
- No real LLM calls in tests (live mode is opt-in and off by default).
- No network in unit tests except mocked transports.
- Synthetic fixtures always flagged; ML metrics never presented as real accuracy.
