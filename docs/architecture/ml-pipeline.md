# ML Pipeline & Predictions

Registry (v0.1): `POST /models/run-synthetic-baseline` trains the pure-Python
L2 logistic regression on deterministic synthetic deliveries
(`ml/pipeline.py`), stores metrics **including trained `weights`** under
`model_parameters`, and stores `validation_scope=synthetic_validation_only`.
Promotion requires owner role.

## Predictions (v0.2)
`POST /predictions` (analyst+) resolves an explicit `model_id` or the latest
**promoted** version; otherwise 409 — predictions from candidate/retired models
are refused. Inference recomputes the same scaled features
(`lead_time/50`, `1-on_time_rate`, `active_disruption`) with the stored weights
(falling back to a deterministic refit if weights are absent) and persists:
probability (Numeric(6,4), check 0..1), risk category
(low <0.35 ≤ medium <0.60 ≤ high <0.80 ≤ critical), features + weights,
feature version `v1`, horizon, limitations, validation scope.

## Honesty constraints
- Every prediction and model carries `synthetic_validation_only` and the
  training limitations until real operational data exists.
- Predictions are read-only intelligence: they cannot create actions,
  approvals, or executions (policy layer unchanged).
- Deterministic: same model + features ⇒ same probability (unit-tested).
