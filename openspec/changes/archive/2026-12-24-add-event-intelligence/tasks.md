## 1. Domain & Contracts
- [x] 1.1 Implement SSRF validator and prompt-injection detector/sanitizer in `packages/domain/security.py`
- [x] 1.2 Implement event taxonomy, normalization, deduplication, and deterministic entity extraction in `packages/domain/events.py`
- [x] 1.3 Add Pydantic v2 contracts for sources, events, observations, entities, and review updates

## 2. Database & API
- [x] 2.1 Add `sources` and `events` SQLAlchemy models + migration `0003_lifecycle_schemas.py`
- [x] 2.2 Implement tenant-scoped ingestion, dedup, mock-LLM claim extraction, and review/correction endpoints
- [x] 2.3 Verify with unit, prompt-injection, SSRF, and Mockoon integration tests
