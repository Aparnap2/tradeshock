# ADR-0002: LangGraph Agent Runtime (Supersedes PydanticAI)

- **Status:** Accepted (supersedes `prd.md` §7.1, §22)
- **Date:** 2026-12-24

## Context
TradeShock requires explicit state transitions, conditional routing, human-in-the-loop approval interrupts, checkpointing, and recoverable long-running investigations.

## Decision
- Standardize on **LangGraph** for agent orchestration.
- Use **Pydantic v2** for schema validation, typed contracts, and structured LLM outputs.
- Do **not** install PydanticAI.

## Consequences
- Single orchestration paradigm with deterministic-first conditional edges and built-in interrupt/checkpoint primitives.
- Reduced dependency surface and no competing agent frameworks.
