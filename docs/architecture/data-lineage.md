# Data Lineage

Every number in TradeShock traces to a persisted formula version and inputs:

| Surface | Lineage carried |
|---|---|
| Event | fingerprint, extraction metadata (adapter, reliability, language, published_at), connector run id via correlation |
| Exposure | `exposure_explain_v1`, match reasons/confidence, contract refs, commitment quantities, gap records |
| Scenario | `impact_v1.0.0` inputs/outputs snapshots, missing-input list |
| Investigation | evidence items (source_ref, content hash, conflicts), document chunk ids + retrieval scores, trace log with rejected claims, stage/engine/failure |
| Recommendation | lineage `{scenario_id, formula_version}` |
| Action | payload hash, approval binding, verification evidence |
| Prediction | model name/version, feature version, weights, limitations, validation scope |
| Report | builder name, row count, synthetic-row count, generation timestamp, neutralization note |
| Monitoring | dedup/suppression keys, rule params, evaluation counts |

Connector runs, audit events (`audit.*`), and usage records
(`observability.usage_records`) share correlation IDs end-to-end, so any UI
value can be traced API → DB → formula version without guessing.
