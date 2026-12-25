# TradeShock — Supplier Disruption Response MVP Checklist

Status: `[ ]` pending · `[~]` in progress · `[x]` verified complete

## Product outcome
Identify a supplier disruption, calculate its operational consequences, and
prepare a verified mitigation decision before it becomes a stockout.

ICP: US small and midsize importers/distributors with international supplier
dependencies. Primary persona: procurement/operations manager.

Every proposed feature must answer: *Does this help an importer detect,
understand, quantify, or mitigate a supplier disruption?*

## Non-goals
General-purpose AI business assistants · generic CRM integrations · autonomous
purchasing/payments · full ERP · general geopolitical dashboards · many
unrelated ML models · complex multi-agent orchestration without measured need ·
Kubernetes/microservices · generic workflow builder · full digital-twin
platform.

## Tasks

### 0. Scope & plan
- [x] 0.1 OpenSpec change `add-supplier-disruption-mvp`, design, spec delta,
  and this checklist
- [x] 0.2 Update README/product positioning and decision log for focused ICP

### 1. Canonical schema & audit
- [x] 1.1 Freeze canonical supplier/site/product/SKU/PO+line/shipment/
  inventory+reorder-threshold/customer-commitment/contract schema and audit
  existing tables against the workflow
- [x] 1.2 Reversible migration `0008_supplier_disruption_mvp` for PO lines,
  inventory reorder point, shipment actual delivery date, and RLS
- [x] 1.3 ORM, contracts, repository, and API support canonical fields with
  tests

### 2. Canonical lifecycle
- [ ] 2.1 Pure lifecycle phase/transition module with tests
- [ ] 2.2 Persist canonical phase and advance through ingest, investigation,
  approval, dispatch, and verification
- [ ] 2.3 Reassessment/no-duplicate enforcement; expose lifecycle in API and UI

### 3. Stockout risk prediction
- [ ] 3.1 Contract and evaluation protocol docs (7/14/30 days, features,
  outputs, chronological split, baselines, calibration, promotion gate)
- [ ] 3.2 Deterministic feature/prediction engine with rule-based fallback
- [ ] 3.3 Synthetic evaluation with temporal split, baselines, metrics, and
  promotion gate
- [ ] 3.4 Persist/register candidate; prediction API with explanations and tests
- [ ] 3.5 Update model UI/API client

### 4. Procurement scenario sandbox
- [ ] 4.1 Deterministic sandbox engine (delay days, demand multiplier,
  alternative supplier lead time, emergency cost, partial fulfilment)
- [ ] 4.2 Persist/API sandbox runs with missing-input reporting and
  non-mutation test
- [ ] 4.3 Scenario UI inputs/outputs

### 5. Qualification suite
- [ ] 5.1 20–30 deterministic business scenarios with expected outcomes,
  including adversarial cases
- [ ] 5.2 Automated acceptance tests around the suite
- [ ] 5.3 Measure detection latency, investigation completion rate, citation
  validity, stockout calibration, exposure correctness, false-positive rate,
  scenario reproducibility, restart recovery, and cost per investigation

### 6. Demonstration & OSS release
- [ ] 6.1 Working demo from event detection through verified mitigation
- [ ] 6.2 Integration acceptance test covering full workflow
- [ ] 6.3 Reproducible OSS release/verification docs with truth tiers and known
  limitations
- [ ] 6.4 Full backend, web, and OpenSpec gates; update master checklist
