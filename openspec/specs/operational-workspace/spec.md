# operational-workspace Specification

## Purpose
TBD - created by archiving change add-core-lifecycle. Update Purpose after archive.
## Requirements
### Requirement: Complete Operational Workspace Without Fabricated Metrics
The Next.js workspace SHALL expose navigable views backed strictly by live `/api/v1/*` endpoints covering overview, supply-chain context, events, exposure, investigations/evidence, impact/scenarios, recommendations/approvals, execution/verification timeline, data import, sources, and audit/usage/cost, with accessible loading, empty, error, and degraded states and zero fabricated demo figures.

#### Scenario: Empty tenant sees honest empty states
- **WHEN** a newly registered tenant with no imported records opens any workspace tab
- **THEN** each view displays an explicit empty state (and option to import or run clearly labelled synthetic seeding) rather than hardcoded metrics

