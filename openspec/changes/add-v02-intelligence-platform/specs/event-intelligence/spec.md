## ADDED Requirements
### Requirement: Connector Synchronization with Persisted Runs
The system SHALL fetch external events through typed adapters (RSS, JSON, GDELT DOC, synthetic), validate every outbound URL (including each redirect target) against SSRF rules, enforce timeouts and response-size bounds with at most 3 attempts, and persist a connector run record (status, fetched/accepted/duplicate/error counts) plus source health counters on both success and failure.

#### Scenario: Synthetic source sync deduplicates redelivered events
- **WHEN** an analyst syncs a synthetic source twice
- **THEN** the second run reports duplicates by content fingerprint and creates no duplicate canonical events

#### Scenario: Fetch failure degrades source health without crashing the API
- **WHEN** a connector endpoint is unreachable or returns invalid payload
- **THEN** the run is persisted as failed, the source is marked degraded with consecutive-failure count incremented, and the sync endpoint returns the failed run instead of a 500 error

### Requirement: Normalized Event Detail and Related Events
The system SHALL store normalized title, language tag, source reliability, and extraction metadata for connector-ingested events, expose an event detail endpoint with sanitized body, and group related events deterministically by shared ports, countries, keywords, and category with transparent reasons.

#### Scenario: Related events share a port
- **WHEN** two events reference port TWKHH in Taiwan with logistics category
- **THEN** each lists the other as related with `shared_port:TWKHH` and `shared_country:TW` reasons
