## Why
TradeShock needs to ingest external disruption signals reliably, normalize timestamps and entities, deduplicate repeated reports, protect against prompt injection and SSRF, and store original source provenance before mapping events to business context.

## What Changes
- Add `sources` and `events` schemas (`event_sources`, `events`, `event_observations`, `event_entities`).
- Add prompt-injection neutralization and SSRF URL validation guards in `packages/domain/src/tradeshock_domain/security.py`.
- Implement event taxonomy (`geopolitical`, `weather`, `logistics`, `regulatory`, `financial`, `operational`), distinct `publication_at` vs `retrieved_at` timestamps, content-hash deduplication, source reliability/freshness tracking, connector interface (with Mockoon-compatible HTTP adapter & mock-LLM structured extraction), and review/correction workflow.
- Expose `/api/v1/sources/*` and `/api/v1/events/*`.

## Impact
- Affected specs: new capability `event-intelligence`
- Affected code: `packages/domain`, `packages/contracts`, `packages/database`, `apps/api`, `tests/`
