# Tasks: Supplier Disruption Response MVP

## 0. Scope & plan
- [x] 0.1 Create OpenSpec change, design, spec delta, and MVP checklist
- [x] 0.2 Update product positioning/README and decision log for focused ICP

## 1. Canonical schema & audit
- [x] 1.1 Write canonical business schema freeze and audit existing tables vs workflow
- [x] 1.2 Add reversible migration 0008 for PO lines, reorder threshold, shipment actual delivery date, and RLS
- [x] 1.3 Update ORM/contracts/repository/API for canonical fields with tests

## 2. Canonical lifecycle
- [x] 2.1 Define lifecycle phase transitions in a pure domain module with tests
- [x] 2.2 Persist canonical phase on investigations and advance it through ingest, investigation, approval, dispatch, and verification
- [x] 2.3 Enforce reassessment/no-duplicate behavior and expose lifecycle in API contracts/UI

## 3. Stockout risk prediction
- [x] 3.1 Write stockout prediction contract and evaluation protocol docs
- [x] 3.2 Implement deterministic stockout feature/prediction engine for 7/14/30 days with rule fallback
- [x] 3.3 Implement chronological evaluation, baselines, calibration, and promotion gate
- [x] 3.4 Persist/register stockout model candidate; add prediction API with explanations and tests
- [x] 3.5 Update model surfaces and API client for stockout prediction

## 4. Procurement scenario sandbox
- [x] 4.1 Implement deterministic procurement sandbox engine (delay, demand, alt lead time, emergency cost, partial fulfilment)
- [x] 4.2 Persist/API sandbox scenarios with missing-input reporting and reset/non-mutation test
- [x] 4.3 Update scenario UI for sandbox inputs and outputs

## 5. Qualification suite
- [ ] 5.1 Create 20–30 deterministic business scenarios with expected outcomes (including all adversarial cases)
- [ ] 5.2 Add automated acceptance tests around the scenario suite
- [ ] 5.3 Measure detection latency, completion rate, citation validity, calibration, exposure correctness, false positives, reproducibility, recovery, and cost

## 6. Demonstration & OS release
- [ ] 6.1 Produce a working demo from event detection through verified mitigation
- [ ] 6.2 Add integration acceptance test covering the full workflow
- [ ] 6.3 Publish reproducible OSS release/verification docs with truth tiers and known limitations
- [ ] 6.4 Run full backend/web/OpenSpec gates and update master checklist
