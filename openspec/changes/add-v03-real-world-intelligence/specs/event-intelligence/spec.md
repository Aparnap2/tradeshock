## ADDED Requirements
### Requirement: Cross-Source Event Corroboration and Reliability Scoring
The system SHALL record each independent observation of a canonical event keyed by publication domain (or configured source when no URL exists), cluster near-duplicate external records deterministically, avoid double-counting the same publication domain, and maintain corroboration status, independent source count, and a reliability-weighted confidence score on the canonical event.

#### Scenario: Independent sources corroborate an event
- **WHEN** two events with matching normalized content are ingested from two different publication domains
- **THEN** one canonical event is kept, its corroboration row set includes both independent source keys, `independent_source_count` becomes 2, `corroboration_status` is `corroborated`, and `corroboration_score` exceeds either single-source reliability

#### Scenario: Same-domain repeat does not inflate corroboration
- **WHEN** the same event text is delivered again from the same publication domain
- **THEN** duplicate count increments but the independent source count and corroboration status do not increase

#### Scenario: Event detail exposes corroborating observations
- **WHEN** a client requests event detail or the corroborations endpoint
- **THEN** the response lists each independent observation with source domain, URL, observed title, reliability, similarity, and match kind

### Requirement: Reliable Scheduled Connector Polling with Crash Recovery
The system SHALL support per-source polling intervals, claim due sources atomically using row-level locks that skip already-claimed sources on PostgreSQL, stamp and clear worker leases, record scheduled run provenance, and recover stale running runs left by a crashed worker without relying on in-memory state.

#### Scenario: Due source is polled once by concurrent workers
- **WHEN** two scheduler workers run concurrently while a configured source is due
- **THEN** exactly one worker claims the source, other workers skip it, and only one scheduled connector run is executed for that cycle

#### Scenario: Lease expiry recovers a crashed run
- **WHEN** a worker claimed a source and crashed leaving a running connector run and an expired lease
- **THEN** the next scheduler pass marks the stale run failed with worker-interruption evidence and safely re-syncs without creating duplicate canonical events

#### Scenario: Polling schedules advance after success
- **WHEN** a scheduled sync succeeds for a source with `poll_interval_seconds`
- **THEN** `next_poll_at` is advanced by the interval and the lease is cleared
