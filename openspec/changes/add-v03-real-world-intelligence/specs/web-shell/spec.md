## ADDED Requirements
### Requirement: Visible Corroboration, Polling, and Dispatch Evidence
The web workspace SHALL surface v0.3 evidence in existing routed views: event corroboration status/sources on intelligence views, connector poll interval configuration on settings, and action dispatch receipt/verification state on decision surfaces, with graceful loading/empty/error states and Zod-validated API schemas.

#### Scenario: Event detail shows corroboration provenance
- **WHEN** an operator opens a corroborated event
- **THEN** the intelligence view shows independent source count, corroboration status/score, and corroborating source links

#### Scenario: Action shows dispatch receipt state
- **WHEN** an action has been dispatched and verified
- **THEN** the decisions surface shows receipt id, verification status, and read-back evidence
