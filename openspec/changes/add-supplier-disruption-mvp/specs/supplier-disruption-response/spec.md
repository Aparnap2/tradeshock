## ADDED Requirements
### Requirement: Focused Product Boundary
TradeShock SHALL be positioned as a Supplier Disruption Response System for US small and midsize importers and distributors whose core outcome is to detect a supplier disruption, calculate its operational consequences, and prepare a verified mitigation decision before a stockout occurs.

#### Scenario: New capability is evaluated against the product boundary
- **WHEN** a candidate feature is proposed
- **THEN** it is accepted only if it helps an importer detect, understand, quantify, or mitigate a supplier disruption

#### Scenario: Explicit non-goals are documented
- **WHEN** the product scope is reviewed
- **THEN** general-purpose business assistants, autonomous purchasing, payments, full ERP, general geopolitical dashboards, multi-agent swarms, Kubernetes, microservices, generic workflow builders, and full digital-twin platforms are listed as non-goals

### Requirement: Canonical Business Context Schema
The system SHALL maintain a tenant-scoped canonical model for suppliers and sites, products and SKUs, purchase orders and line items, inventory positions and reorder thresholds, shipments, customer commitments, and supplier contracts, preserving explicit missing values and synthetic labels.

#### Scenario: Schema audit maps every workflow entity
- **WHEN** the canonical schema audit is read
- **THEN** each workflow entity is mapped to existing tables or explicitly listed as a gap/deferral

#### Scenario: Missing inventory is not silently defaulted
- **WHEN** an inventory quantity or average daily demand is absent
- **THEN** the system reports the field as missing and does not treat it as zero or fabricate coverage

### Requirement: Canonical Disruption Investigation Lifecycle
The system SHALL use one persisted lifecycle for supplier disruption investigations: detected → corroborated → exposure_scoped → stockout_scored → investigated → decision_ready → approved → dispatched → verified, with explicit branches for needs_more_evidence, closed_no_exposure, and failed.

#### Scenario: Investigation advances through canonical phases
- **WHEN** an event is ingested and investigated
- **THEN** the investigation records each completed phase and reaches decision_ready, needs_more_evidence, or closed_no_exposure with an explainable reason

#### Scenario: Consequential action requires approval
- **WHEN** an action would contact a supplier or modify a purchase order
- **THEN** dispatch is blocked until a human approves the exact payload hash

#### Scenario: Reassessment resumes the same investigation
- **WHEN** new evidence arrives for an existing investigation
- **THEN** reassessment resumes the persisted investigation and does not create a duplicate investigation for the same event

### Requirement: Stockout Risk Prediction Contract
The system SHALL provide an explainable SKU stockout-risk prediction contract for 7, 14, and 30-day horizons using inventory, demand, open purchase orders, delivery timing, supplier lead-time and delay history, supplier concentration, safety-stock, and known disruption indicators, and SHALL expose model version, feature contributions, risk category, data-quality/confidence indicators, validation scope, and limitations.

#### Scenario: Prediction returns all horizons and explanations
- **WHEN** a valid stockout prediction request is made with a promoted model
- **THEN** the response includes probabilities for 7, 14, and 30 days, risk categories, feature contributions, model version, validation scope, and limitations

#### Scenario: Synthetic evaluation is labelled honestly
- **WHEN** a model is trained or evaluated on synthetic data
- **THEN** its validation scope is synthetic_validation_only and it is not represented as real-world predictive accuracy

#### Scenario: Model unavailable falls back deterministically
- **WHEN** no promoted model version is available
- **THEN** the system returns a deterministic rule-based risk estimate labelled as a fallback rather than failing or inventing a model score

### Requirement: Model Evaluation And Promotion Gate
The ML evaluation protocol SHALL use chronological train/validation/test splits, compare against simple baselines (historical rate and deterministic coverage rule), report precision, recall, false-alert rate, Brier score, and calibration by probability bucket, and require explicit owner approval plus metric thresholds before promotion.

#### Scenario: Temporal split prevents leakage
- **WHEN** evaluation data is split
- **THEN** all test periods occur after training/validation periods and the split ordering is asserted in tests

#### Scenario: Unqualified candidate cannot be promoted
- **WHEN** a candidate fails baseline or metric gates
- **THEN** promotion is rejected with recorded reasons

### Requirement: Procurement Scenario Sandbox
The system SHALL provide a deterministic, seedable, resettable scenario sandbox that models supplier delay days, demand rate, alternative supplier lead time, emergency procurement cost, and partial fulfilment, and returns per-SKU and aggregate operational/financial consequences with explicit missing inputs and formula version.

#### Scenario: Standard delay presets produce deterministic consequences
- **WHEN** a user runs 7, 14, or 30-day delay scenarios against the same seeded environment
- **THEN** outputs are identical across repeated runs and show increasing stockout coverage as delay increases

#### Scenario: Scenario does not mutate live procurement data
- **WHEN** a sandbox scenario is executed
- **THEN** it persists only the scenario run/snapshot and does not alter live supplier, PO, inventory, or commitment records

### Requirement: Deterministic Scenario Qualification Suite
The project SHALL maintain 20–30 deterministic business scenarios with expected outcomes, including adversarial cases for duplicate/conflicting/false reports, missing or stale data, supplier substitution, model/LLM unavailability, duplicate approval, receiver timeout, new events during investigation, and cross-tenant injection, plus automated end-to-end acceptance tests around them.

#### Scenario: Scenario suite has expected outcomes
- **WHEN** the scenario qualification suite runs
- **THEN** every scenario is deterministic and asserts its documented expected outcome

#### Scenario: Cross-tenant injection is rejected
- **WHEN** a tenant references another tenant's supplier, PO, SKU, event, or investigation
- **THEN** access is rejected and no cross-tenant data is returned

### Requirement: Honest OSS Release And Reproducible Verification
The project SHALL publish reproducible setup, test, demo, and truth-tier documentation for the MVP without claiming real customer validation, real supplier communications, or real-world predictive accuracy.

#### Scenario: Release report distinguishes evidence tiers
- **WHEN** the MVP release report is read
- **THEN** implemented, verified, and operationally proven claims are separated, and synthetic-only evidence is labelled synthetic_validation_only
