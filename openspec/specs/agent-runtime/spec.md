# agent-runtime Specification

## Purpose
TBD - created by archiving change add-foundation-scaffold. Update Purpose after archive.
## Requirements
### Requirement: LangGraph Orchestration Skeleton
The `packages/agent-runtime` package SHALL standardize on **LangGraph** (with Pydantic v2 typed state and contracts) to implement a minimal compiled `StateGraph` demonstrating explicit state transitions, conditional routing, a checkpointing interface, and a human-approval interrupt boundary.

#### Scenario: Deterministic path completes without calling an LLM
- **WHEN** the skeleton graph runs with an input eligible for deterministic handling
- **THEN** it routes through the deterministic path, transitions to completion, and records zero LLM calls

#### Scenario: Graph exposes a checkpointing interface
- **WHEN** the skeleton graph is executed in tests with an in-memory checkpointer
- **THEN** graph state checkpoints are persisted and resumable by thread/investigation identifier

### Requirement: Provider-Agnostic LLM and Embedding Interface
LLM and embedding calls SHALL pass through provider-agnostic protocols supporting configurable OpenAI-compatible HTTP endpoints (including local Ollama and hosted providers) and configurable embedding models, with no hardcoded model names in application logic.

#### Scenario: LLM provider is swappable via configuration
- **WHEN** configuration changes from a local Ollama OpenAI-compatible base URL to a hosted OpenAI-compatible base URL and model name
- **THEN** the runtime constructs the configured provider without code changes

#### Scenario: Deterministic workflows remain operational without a paid LLM
- **WHEN** no external LLM API key is configured
- **THEN** the API, worker skeleton, deterministic calculations, and unit tests still start and pass

### Requirement: Bounded LLM Execution Controls
Every LLM provider invocation SHALL enforce a bounded timeout, retry limit with backoff, token budget, Pydantic v2 structured output validation, provider-level typed error handling, and usage/cost tracking.

#### Scenario: Timed-out or malformed LLM output fails safely
- **WHEN** a mocked LLM provider times out past its configured limit or returns output failing Pydantic v2 schema validation
- **THEN** retries stop at the configured retry limit, a typed provider error is returned, and no unvalidated text is accepted as structured data

#### Scenario: Request exceeding token budget is rejected before dispatch
- **WHEN** a caller attempts an LLM request whose configured budget limit is exceeded
- **THEN** the adapter refuses to execute the external call and raises a typed budget-exceeded error

