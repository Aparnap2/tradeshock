# ADR-0005: Provider-Agnostic LLM and Embedding Abstraction

- **Status:** Accepted
- **Date:** 2026-12-24

## Context
TradeShock must avoid hardcoded model names, vendor lock-in, and mandatory paid API keys for deterministic workflows or tests.

## Decision
- Define `LLMProvider` and `EmbeddingProvider` protocols in `packages/agent-runtime`.
- Implement an OpenAI-compatible HTTP adapter supporting both local **Ollama** and hosted OpenAI-compatible endpoints, configured strictly via env vars.
- Enforce timeouts, token budgets, retry limits with exponential backoff, Pydantic v2 structured output validation, typed provider errors, and `observability.usage_records` emission.
- Use **Mockoon** (`mockoon-cli`) environments under `tests/fixtures/mockoon/` for deterministic HTTP integration and failure-injection tests.

## Consequences
- Zero paid API cost for deterministic workflows, unit tests, and integration tests.
