## ADDED Requirements
### Requirement: Proactive Monitoring with Dedup and Cooldown
The system SHALL evaluate deterministic monitoring rules (exposure threshold, critical-supplier region event, shipment delay, inventory below safety, new event for investigation) on ingest, sync, reassessment, and manual evaluation; persist alerts with dedup keys; suppress repeats inside the rule cooldown window; and record in-app notifications per alert.

#### Scenario: Repeated evaluation does not duplicate alerts
- **WHEN** monitoring is evaluated twice within the cooldown window for the same condition
- **THEN** the second evaluation triggers zero new alerts and reports suppressed duplicates

### Requirement: Governed Tenant Reporting
The system SHALL generate tenant-scoped reports (events, suppliers, exposure, investigations, scenarios, recommendations, monitoring, decisions) as JSON and as CSV with spreadsheet formula-injection neutralization; every CSV export SHALL be audit-logged.

#### Scenario: Formula-leading cell is neutralized in CSV export
- **WHEN** a report row title begins with `=`
- **THEN** the exported CSV cell is prefixed with an apostrophe and an export audit event is recorded
