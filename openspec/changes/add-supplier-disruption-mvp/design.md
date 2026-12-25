# Design: Supplier Disruption Response MVP

## Context
v0.3 proved durable investigation checkpoints, semantic RAG, corroboration,
scheduled polling, governed dispatch, RLS, and evidence capture. The remaining
gap is product coherence: the workflow, schema, ML target, sandbox model, and
qualification scenarios must all point at one operational outcome.

The ICP is US-based SMB importers/distributors with international supplier
dependencies. The primary persona is a procurement/operations manager. The
product promise is: *Know what changed, what it affects, what it might cost,
and what to do next.*

## Goals / Non-Goals
- **Goals**
  - Freeze one canonical business-context schema and audit it against the
    workflow.
  - Define one disruption investigation lifecycle with explicit uncertainty
    and human-approval gates.
  - Ship one useful, explainable ML decision feature: SKU stockout risk at
    7/14/30 days, with baselines, temporal evaluation, versioning, and a
    promotion gate.
  - Make the scenario sandbox a real product capability for procurement
    decisions.
  - Prove correctness with 20–30 deterministic scenarios and automated
    end-to-end acceptance tests.
  - Publish reproducible setup, test, and demo instructions with honest truth
    tiers.
- **Non-Goals**
  - General-purpose AI business assistants, generic CRM integrations,
    autonomous purchasing, payments, full ERP, general geopolitical
    dashboards, many unrelated ML models, multi-agent swarms, Kubernetes,
    microservices, a generic workflow builder, or a full digital-twin platform.
  - Claiming real-world predictive accuracy from synthetic fixtures.
  - Removing v0.3 security/durability capabilities (RLS, SSRF guard,
    prompt-injection fencing, checkpoints, idempotent dispatch).

## Decisions

### Canonical schema
The MVP canonical entities are:
- `Supplier` + `SupplierSite`
- `Product` + `Sku` + optional `Material` + `SupplierProduct`
- `PurchaseOrder` + `PurchaseOrderLine` (legacy single-line fields remain
  readable for backward compatibility; lines become authoritative)
- `InventoryPosition` (on-hand, reserved, average daily demand, safety stock
  days, optional reorder point)
- `Shipment` (PO link, ETA, optional actual delivery date, status)
- `Customer` + `CustomerCommitment`
- `SupplierContract` + `Warehouse`

All records remain tenant-scoped, carry explicit missing-field lists where
applicable, and label synthetic fixtures. Missing values stay missing; they are
not silently defaulted to zero, today, or USD.

### Canonical investigation lifecycle
Persisted lifecycle phases:
`detected -> corroborated -> exposure_scoped -> stockout_scored ->
investigated -> decision_ready -> approved -> dispatched -> verified`.

Branches:
- `needs_more_evidence` when evidence is insufficient or contradictory.
- `closed_no_exposure` when no supplier matches.
- `failed` with a recorded reason when execution fails.
- Reassessment resumes from the current checkpoint and can refresh exposure,
  evidence, and impact artifacts without duplicating investigations.

The lifecycle records the phase; action approval/dispatch/verification records
remain the source of truth for consequential writes. The agent may read,
calculate, investigate, and recommend autonomously; send/modify/commit actions
require explicit human approval bound to the payload hash.

### Stockout-risk prediction contract
The first user-facing model predicts **probability of stockout within 7, 14,
and 30 days** for a SKU/context.

Inputs: current available inventory, average daily demand, open PO quantity,
expected delivery timing, supplier lead-time history, historical delay
frequency, supplier concentration, known disruption indicator, and safety-stock
buffer.

Outputs: probability for each horizon, risk category, feature contributions,
model name/version, prediction timestamp, validation scope, data-quality /
confidence indicators, and limitations.

Evaluation protocol:
- chronological train/validation/test split (no leakage),
- comparison against simple baselines (historical stockout rate and a
  deterministic coverage rule),
- metrics: precision, recall, false-alert rate, Brier score, calibration by
  probability bucket, sample counts,
- promotion gate: explicit owner approval plus configured metric thresholds;
  synthetic models remain labelled `synthetic_validation_only` and cannot be
  presented as validated production accuracy,
- deterministic rules fallback when no promoted model is available.

### Sandbox scenario model
A scenario input is a deterministic snapshot:
- seeded business environment (suppliers, SKUs, POs, inventory, commitments),
- disruption delay in days (including 7/14/30 presets),
- demand multiplier,
- alternative supplier lead time and qualification status,
- emergency procurement cost/premium,
- partial fulfilment ratio,
- optional injected failure mode.

Outputs are deterministic per SKU and aggregate coverage, stockout days,
unmet units, cost of each mitigation, and missing-input list. Scenarios are
resettable and never mutate live procurement data. Formula version is stored
with each run.

### Qualification suite
Create 20–30 deterministic business scenarios with expected outcomes, including
the adversarial cases from the product brief (supplier shutdown, shipment
delay, duplicate news, conflicting news, false report, missing inventory,
stale supplier data, supplier substitution, model unavailable, LLM
unavailable, duplicate approval, receiver timeout, new event during
investigation, cross-tenant injection). Tests assert expected outcomes,
reproducibility, failure recovery, and metric calculation; they do not
manufacture real-world accuracy claims.

## Risks / Trade-offs
- **Schema migration risk** → additive migration with backfill, reversible
  downgrade, and PG16 integration tests.
- **ML overclaiming** → explicit `synthetic_validation_only`, baseline and
  calibration reporting, promotion gate, and deterministic fallback.
- **Scope creep** → every task must map to the focused product promise; defer
  anything that does not.
- **Sandbox realism vs determinism** → deterministic model with explicit
  assumptions; no hidden randomness.

## Migration Plan
1. Land docs/spec/plan (this change).
2. Add reversible migration 0008 and update ORM/contracts/repository with
   backward-compatible fields.
3. Add lifecycle, ML, sandbox, and scenario qualification in separate
   atomic commits, each with tests and gates.
4. Update docs and publish the MVP release report.
