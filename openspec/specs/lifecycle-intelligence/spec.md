# lifecycle-intelligence Specification

## Purpose
TBD - created by archiving change add-core-lifecycle. Update Purpose after archive.
## Requirements
### Requirement: Explainable Exposure Mapping
The system SHALL deterministically map events to tenant suppliers, sites, products, SKUs, purchase orders, inventory positions, and shipments using country, region, port, category, and entity links, reporting direct vs indirect exposure, confidence, freshness, and explicit missing-dependency gaps.

#### Scenario: Port disruption exposes dependent supplier, SKUs, POs, and shipments
- **WHEN** a logistics disruption affects port `TWKHH` or country `TW`
- **THEN** exposure mapping identifies `SUP-TW-001`, linked SKUs, open/in-transit POs, inventory positions, and shipments with matching explanation reasons

### Requirement: Deterministic Impact and Scenario Calculations
All operational and financial impact calculations SHALL execute in deterministic Python `Decimal` logic (never in an LLM), returning versioned formula identifiers, input snapshots, explicit missing-input warnings, inventory coverage days, delayed supply, stockout windows, and best/base/worst scenario comparisons.

#### Scenario: Stockout window and financial exposure match verified fixture
- **WHEN** a SKU has 180 units on hand, 12 units/day demand, 30-day disruption delay, and $185 unit cost
- **THEN** coverage days equal `15.00`, potential shortage equals `180.00` units, and formula version `impact_v1.0.0` is recorded

### Requirement: Evidence-Backed Bounded Investigations
Investigations SHALL execute via a bounded LangGraph workflow enforcing deterministic pre-checks before LLM calls, step/token/retry budgets, explicit `fact`/`inference`/`assumption`/`unknown` classification, conflict preservation, citation verification rejecting fabricated citations, and resumable human-review interrupts.

#### Scenario: Fabricated citation is rejected
- **WHEN** an investigation claim references an evidence ID not present in the persisted evidence set
- **THEN** validation rejects the unsupported claim rather than presenting it as grounded evidence

### Requirement: Policy-Enforced Human Approval and Verified Execution
Consequential actions SHALL require explicit human approval bound to a SHA-256 payload hash, expire or revoke safely, execute idempotently with dry-run support and independent verification, and MUST block unauthorized purchasing, payments, or autonomous supplier switching outside the LLM.

#### Scenario: Tampered payload invalidates approval
- **WHEN** an approved action's payload changes after approval
- **THEN** execution is rejected before dispatch with an approval-hash mismatch error

#### Scenario: Forbidden autonomous action is hard-blocked
- **WHEN** any caller attempts to execute `execute_payment` or `autonomous_purchase`
- **THEN** the policy engine denies execution regardless of LLM recommendation

