## ADDED Requirements
### Requirement: Persisted Predictions from Promoted Models Only
The system SHALL create predictions only from promoted model versions, persist probability, risk category, features, horizon, and limitations per prediction, and label every prediction `synthetic_validation_only` until trained on real operational data.

#### Scenario: Prediction without a promoted model is refused
- **WHEN** a tenant with no promoted model requests a prediction
- **THEN** the API returns 409 Conflict and stores nothing

#### Scenario: Promoted-model prediction is persisted with lineage
- **WHEN** an analyst creates a prediction after promotion
- **THEN** the stored prediction carries model name/version, feature version, limitations, and `synthetic_validation_only` scope
