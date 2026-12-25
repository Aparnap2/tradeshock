# Change: Add Supplier Disruption Response MVP

## Why
TradeShock's v0.3 architecture is capable, but the product surface is still
broader than the painful operational problem it should solve. Small and
midsize US importers and distributors need one concrete outcome: identify a
supplier disruption, calculate its operational consequences, and prepare a
verified mitigation decision before a stockout occurs.

The next milestone is therefore a domain-convergence and product-validation
phase, not another architecture expansion. Every new capability must answer:
*Does this help an importer detect, understand, quantify, or mitigate a
supplier disruption?*

## What Changes
- **Narrow the product**: position TradeShock as a focused **Supplier
  Disruption Response System** for US SMB importers/distributors. Defer
  general-purpose CRM, autonomous purchasing, full ERP, generic work flow
  builders, digital-twin platforms, and unrelated dashboards.
- **Freeze the canonical schema**: define and audit the supplier, site,
  product, SKU, purchase-order/line, shipment, inventory/reorder-threshold,
  customer-commitment, and contract records required by the workflow. Close
  concrete schema gaps with a reversible migration rather than another
  architectural rewrite.
- **Define one lifecycle**: `detected -> corroborated -> exposure_scoped ->
  stockout_scored -> investigated -> decision_ready -> approved ->
  dispatched -> verified`, with explicit branches for insufficient evidence,
  contradictions, and reassessment.
- **Replace the first ML use case**: ship an explainable SKU stockout-risk
  contract (7/14/30-day horizon) with chronological splits, simple baselines,
  calibration/metrics, model versioning, data-quality/confidence indicators,
  deterministic fallback, and an explicit promotion gate. Synthetic results
  remain labelled `synthetic_validation_only`.
- **Refine the scenario sandbox**: model delay days, demand rate, alternative
  supplier lead time, emergency procurement cost, and partial fulfilment as
  deterministic, seedable, resettable scenarios.
- **Qualify with scenarios**: create 20–30 deterministic business scenarios
  with expected outcomes (including adversarial cases) and automated
  end-to-end acceptance tests around them.
- **Publish honestly**: produce a reproducible OSS release/demo with truth
  tiers and known limitations; never claim real demand or predictive accuracy
  without real customer evidence.

## Impact
- Affected specs: new `supplier-disruption-response` capability; updates to
  `supply-chain-domain`, `lifecycle-intelligence`, `ml-pipeline`,
  `operational-workspace`, and `database-foundation` as implementation lands.
- Affected code: `packages/database` (ORM/migration), `packages/contracts`,
  `packages/domain`, `ml/`, `apps/api`, `apps/web`, tests, and docs.
- New reversible migration `0008_supplier_disruption_mvp`.
- Non-breaking for existing v0.2/v0.3 endpoints where possible; legacy fields
  remain readable while canonical fields become authoritative.
