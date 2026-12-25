## ADDED Requirements
### Requirement: NAT64-Aware SSRF Validation Without Weakening Protections
The system SHALL inspect resolved A and AAAA addresses for outbound connector URLs and unwrap RFC 6052 NAT64 (`64:ff9b::/96`) and IPv4-mapped IPv6 (`::ffff:0:0/96`) addresses so public IPv4 destinations remain reachable on DNS64 networks while embedded private, loopback, link-local, metadata, multicast, reserved, and unspecified addresses remain strictly blocked.

#### Scenario: Public destination wrapped in NAT64 is allowed
- **WHEN** a hostname resolves to a public IPv4 address or its RFC 6052 NAT64 representation
- **THEN** `validate_outbound_url` accepts the URL

#### Scenario: Private or metadata destination wrapped in NAT64 or IPv4-mapped IPv6 is blocked
- **WHEN** an outbound URL targets or resolves to loopback, RFC1918, or `169.254.169.254` encoded directly, via IPv4-mapped IPv6, or via NAT64
- **THEN** `validate_outbound_url` raises `AuthorizationError`

### Requirement: Release Qualification Evidence Before Merge
The system SHALL record reproducible qualification evidence for real public feed ingestion, scheduler crash/soak cycles, database pool resilience, restore-archive integrity verification, and security scanner results, honestly distinguishing tested, deferred, and unavailable items before merging to `main`.

#### Scenario: Corrupted backup archive fails restore verification cleanly
- **WHEN** a restore attempt runs against a truncated or corrupted dump archive
- **THEN** the restore exits non-zero without altering the primary database

#### Scenario: Release qualification report distinguishes real vs synthetic inputs
- **WHEN** the qualification report is published
- **THEN** it explicitly labels real external feeds, real PostgreSQL/LLM/receiver runs, synthetic internal business data, and unexecuted checks (such as 72-hour wall-clock soak)
