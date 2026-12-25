## ADDED Requirements
### Requirement: Governed Action Dispatch with Read-Back Verification
The system SHALL execute approved non-dry-run actions through an idempotent HTTP dispatch outbox targeting an operator-configured receiver, enforce approval status, expiry, and payload-hash binding, persist receipts and attempt history, independently verify the delivery by reading it back, and fail closed when dispatch is not configured.

#### Scenario: Approved action dispatches and verifies once
- **WHEN** an approved action is executed with `dry_run=false` and the receiver is configured
- **THEN** the receiver stores one delivery keyed by the action idempotency key, the response receipt id and payload hash are echoed back, read-back verification matches, and the action becomes `executed` with `verification_status=verified`

#### Scenario: Duplicate execute reuses the same receiver delivery
- **WHEN** execute is called again or concurrently for the same approved action
- **THEN** the receiver stores exactly one delivery for that idempotency key and no duplicate side effect is created

#### Scenario: Payload drift or missing approval is rejected
- **WHEN** execution is attempted with a payload that differs from the approved hash or without approval
- **THEN** the request is rejected before any outbound HTTP call is made

#### Scenario: Dispatch disabled fails closed
- **WHEN** live dispatch is requested while `ACTION_DISPATCH_ENABLED` is false or no receiver URL is configured
- **THEN** the API returns a conflict error without recording an execution or sending HTTP traffic

#### Scenario: Receiver verification mismatch fails the action
- **WHEN** the receiver's read-back receipt or payload hash does not match the approved dispatch
- **THEN** the action is marked failed with verification evidence and an audit failure event

### Requirement: Controlled Receiver for Operational Proof
The system SHALL include a controlled receiver with persistent storage exposing idempotent delivery ingestion, delivery read-back by idempotency key, and health endpoints; identical idempotency keys with different payload hashes SHALL be rejected with conflict.

#### Scenario: Idempotency key reuse with different payload conflicts
- **WHEN** the receiver receives an existing idempotency key with a different payload hash
- **THEN** it returns HTTP 409 and preserves the original delivery unchanged

#### Scenario: Stale dispatch recovers after worker crash
- **WHEN** a dispatch row is left pending or sent with an expired lease
- **THEN** the recovery pass re-dispatches using the same idempotency key, reads back the receipt, and marks the action verified without a duplicate receiver delivery
