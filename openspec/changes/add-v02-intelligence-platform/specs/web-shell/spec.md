## ADDED Requirements
### Requirement: Twelve Routed Decision Surfaces
The web application SHALL expose twelve routed surfaces — Command Center, Global Intelligence, Investigations, Business Exposure, Suppliers, Scenarios & Forecasts, Decision Workspace, Monitoring & Alerts, Reports, Models & Evaluation, Audit & Governance, Settings — each backed by live tenant API data with loading, empty, and error states and zero horizontal overflow at mobile width.

#### Scenario: Direct navigation to a deep route renders its surface
- **WHEN** an authenticated user opens `/monitoring`
- **THEN** the Monitoring & Alerts surface renders with live rules, alerts, and notifications (or honest empty states)
