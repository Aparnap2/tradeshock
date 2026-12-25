# Stockout Risk Prediction Contract And Evaluation Protocol

## Purpose

The first user-facing TradeShock model answers one operational question:
**what is the probability that a SKU stocks out within 7, 14, and 30 days?**
It exists to prioritize disruption investigations and mitigation decisions. It
does not place orders, change purchase orders, or replace human approval.

## Scope And Honest Labelling

- Evaluation on synthetic fixtures is labelled `synthetic_validation_only`.
  It validates pipeline correctness, temporal leakage prevention,
  reproducibility, calibration mechanics, and failure handling only.
- Synthetic metrics MUST NOT be represented as real-world predictive accuracy.
- When no promoted model is available, the prediction API returns a
  deterministic coverage-rule fallback labelled `rule_based_fallback` instead
  of failing or fabricating a model score.

## Prediction Inputs

The request carries a tenant-scoped SKU context. Missing fields are reported
explicitly and never defaulted to zero, today, or USD.

| Field | Meaning |
| --- | --- |
| `sku_id` | Canonical SKU identifier |
| `available_qty` | On-hand minus reserved quantity |
| `avg_daily_demand` | Average daily demand units |
| `open_po_qty` | Open/in-transit purchase-order quantity for the SKU |
| `next_po_expected_date` | Earliest open PO expected delivery date |
| `safety_stock_days` | Buffer days |
| `reorder_point` | Optional reorder threshold units |
| `supplier_lead_time_days` | Supplier average lead time |
| `supplier_on_time_rate` | Historical supplier on-time rate |
| `supplier_delay_count` | Historical delayed shipment count |
| `supplier_shipment_count` | Historical shipment count |
| `supplier_concentration` | Share of SKU supply from this supplier (0-1) |
| `active_disruption` | Whether a relevant disruption is currently open |
| `disruption_severity` | `none`, `low`, `medium`, `high`, `critical` |
| `supplier_substitutable` | Whether an alternative supplier is qualified |

## Prediction Outputs

| Field | Requirement |
| --- | --- |
| `horizon_7d_probability` | Probability of stockout within 7 days (0-1) |
| `horizon_14d_probability` | Probability within 14 days (0-1) |
| `horizon_30d_probability` | Probability within 30 days (0-1) |
| `horizon_7d_risk` / `14d` / `30d` | Risk category: `low`, `medium`, `high`, `critical` |
| `feature_contributions` | Per-feature signed contribution for each horizon |
| `model_name` | Model identifier or `coverage-rule-fallback` |
| `model_version` | Registered version or `fallback-v1` |
| `prediction_mode` | `promoted_model` or `rule_based_fallback` |
| `validation_scope` | `synthetic_validation_only`, `unvalidated_fallback`, or customer-approved scope |
| `predicted_at` | UTC prediction timestamp |
| `missing_inputs` | Explicit list of absent inputs used by confidence |
| `data_quality_score` | 0-1 quality/confidence indicator from input completeness |
| `confidence` | `low`, `medium`, `high` derived from quality and validation scope |
| `limitations` | Explicit list of applicability/validation limits |

Probabilities are monotonic across horizons:
`p_7d <= p_14d <= p_30d`.

## Deterministic Rule Fallback

When no promoted stockout model is available, the fallback computes:
- daily net position = `available_qty + expected_incoming_by_horizon -
  avg_daily_demand * horizon`,
- coverage days = `(available_qty + expected_incoming_by_horizon) /
  avg_daily_demand` when demand is known and positive,
- deterministic probability bands from coverage days, safety-stock buffer,
  known disruption severity, and supplier reliability,
- Feature-level contributions explaining the bands.

Missing `avg_daily_demand` or `available_qty` produces an explicit missing
input, low confidence, and a bounded probability rather than a fabricated
zero-demand model.

## Evaluation Protocol

### Dataset And Time Ordering

- Evaluation rows are SKU/day (or snapshot) observations with a label:
  `1` if the SKU stocked out inside the horizon window, else `0`.
- Each row has an observation timestamp and horizon.
- Splits are strictly chronological by observation timestamp:
  train <= validation < test. No random shuffling across time.
- Tests MUST assert every test timestamp is later than every validation
  timestamp and every validation timestamp is later than every train timestamp.

### Baselines

Every candidate is compared against:
1. **Historical stockout rate baseline**: constant probability equal to the
   training-set positive rate.
2. **Deterministic coverage rule**: rule fallback probability above.

### Metrics

For each horizon on validation and test splits:
- precision at configured threshold (default 0.5),
- recall at configured threshold,
- false-alert rate (`FP / (FP + TN)`),
- Brier score (mean squared probability error),
- calibration by probability bucket (e.g. 0-0.2, 0.2-0.4, 0.4-0.6,
  0.6-0.8, 0.8-1.0) with predicted mean vs observed frequency and bucket
  sample counts,
- sample counts for split and horizon.

Metrics include sample counts because tiny synthetic test sets produce high
variance and must be read as pipeline validation only.

### Promotion Gate

A candidate is promoted only when all of the following hold:
1. Explicit owner/admin approval is supplied. Approval is never inferred.
2. Every horizon has at least the configured minimum test sample count
   (default 20).
3. Candidate test Brier score improves on both baselines for each horizon.
4. Candidate test recall meets the configured minimum (default 0.70).
5. Candidate test false-alert rate does not exceed the configured maximum
   (default 0.25).
6. Validation and test metrics do not show a configured drift violation
   (candidate test Brier worse than validation Brier by more than 0.10).

Rejected candidates return a recorded list of failed gate reasons. Synthetic
candidates remain labelled `synthetic_validation_only` even after promotion and
cannot be presented as validated production accuracy.

## API Contract

- `POST /api/v1/ml/stockout/predict` returns a prediction (promoted model if
  available, otherwise the labelled fallback).
- `POST /api/v1/ml/stockout/evaluate` (or the existing model registry run
  endpoint) registers a synthetic candidate with evaluation report and
  explicit `validation_scope: synthetic_validation_only`.
- `POST /api/v1/models/{model_id}/promote` records owner approval and refuses
  promotion when gate reasons exist.

## Non-Goals

- No real customer accuracy claim from synthetic fixtures.
- No LLM calls in stockout scoring.
- No autonomous purchasing or supplier switching.
- No unrelated model collection; supplier delay risk remains a separate
  earlier model and is not silently re-labelled as stockout risk.
