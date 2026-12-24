## ADDED Requirements
### Requirement: Semantic Embedding Backend for Tenant Retrieval
The system SHALL support a real local semantic embedding backend (`bge-small-en-v1.5`, 384 dimensions) as the application default for tenant document chunks in pgvector while retaining a deterministic hash backend for offline tests and a provider backend when explicitly configured. Documents SHALL record the embedding model used, stale chunk vectors SHALL be re-embedded lazily or via a reindex command, and retrieval SHALL use the active model's query embedding in hybrid lexical+vector ranking.

#### Scenario: Semantic retrieval matches vocabulary-different text
- **WHEN** a tenant document discusses seaport congestion and the query asks about harbour delay using different wording
- **THEN** the chunk is retrieved with a positive vector similarity from the semantic model, and the persisted embedding row records the semantic model name and 384 dimensions

#### Scenario: Offline tests pin deterministic hash embeddings
- **WHEN** tests configure the hash embedding backend
- **THEN** ingestion and retrieval use `hash-bow-v1` deterministically with no model download or network access

#### Scenario: Reindex upgrades existing documents
- **WHEN** the reindex command runs for a tenant with legacy `hash-bow-v1` chunks
- **THEN** chunk vectors are replaced with the active semantic model vectors and document metadata reflects the active model

### Requirement: Grounded Live LLM Verification
The system SHALL keep live LLM investigation opt-in, call only configured providers for structured synthesis, reject any claim whose cited evidence IDs are missing or fabricated, fall back deterministically to `MOCK_LLM` output with a recorded failure reason, and persist provider usage records for live calls.

#### Scenario: Live provider citation is accepted
- **WHEN** live LLM output cites only evidence IDs persisted for the investigation
- **THEN** the investigation records `engine_mode=LIVE_LLM` with the verified summary and usage tokens

#### Scenario: Fabricated citation is rejected
- **WHEN** live LLM output cites an evidence ID not present in the investigation evidence
- **THEN** the claim is rejected, deterministic fallback summary is stored, and `failure_reason` records citation rejection

#### Scenario: Provider failure falls back without crashing
- **WHEN** the configured provider errors or exceeds the token budget
- **THEN** the investigation completes with `LIVE_LLM_FALLBACK_MOCK` and the failure reason rather than failing the request
