"""Deterministic ML prediction inference backed by promoted synthetic model versions."""

from __future__ import annotations

import math
from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

from tradeshock_contracts.intelligence import PredictionRequest, PredictionResponse
from tradeshock_database.lifecycle_models import MLModelVersionModel

FEATURE_VERSION = "v1"
TARGET_NAME = "late_delivery_risk"
DELAY_MODEL_NAME = "supplier-delay-logreg"


def _sigmoid(value: float) -> float:
    clamped = max(-30.0, min(30.0, value))
    return 1.0 / (1.0 + math.exp(-clamped))


def _model_weights(model: MLModelVersionModel) -> list[float]:
    """Read trained weights from stored metrics, or deterministically refit synthetic baseline."""
    metrics = model.metrics if isinstance(model.metrics, dict) else {}
    params = metrics.get("model_parameters")
    if isinstance(params, dict):
        raw = params.get("weights")
        if isinstance(raw, list) and len(raw) == 4:
            try:
                return [float(v) for v in raw]
            except (TypeError, ValueError):
                pass
    import sys
    from pathlib import Path

    repo_root = str(Path(__file__).resolve().parents[4])
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)
    from ml.pipeline import run_synthetic_delay_experiment

    fallback = run_synthetic_delay_experiment()
    raw_weights = fallback.get("weights")
    if isinstance(raw_weights, list) and len(raw_weights) == 4:
        return [float(v) for v in raw_weights]
    return [0.0, 0.0, 0.0, 0.0]


def risk_category(probability: float) -> str:
    if probability >= 0.80:
        return "critical"
    if probability >= 0.60:
        return "high"
    if probability >= 0.35:
        return "medium"
    return "low"


def predict_with_model(
    model: MLModelVersionModel, request: PredictionRequest
) -> PredictionResponse:
    """Compute deterministic probability + persistable fields for a prediction request."""
    weights = _model_weights(model)
    features = [
        1.0,
        request.lead_time_days / 50.0,
        1.0 - request.on_time_rate,
        float(1 if request.active_disruption else 0),
    ]
    z = sum(w * f for w, f in zip(weights, features, strict=True))
    probability = round(_sigmoid(z), 4)
    category = risk_category(probability)
    limitations = list(model.limitations) if isinstance(model.limitations, list) else []
    feature_payload = {
        "intercept": 1.0,
        "lead_time_scaled": round(request.lead_time_days / 50.0, 6),
        "on_time_rate_gap": round(1.0 - request.on_time_rate, 6),
        "active_disruption": 1 if request.active_disruption else 0,
        "raw_lead_time_days": request.lead_time_days,
        "raw_on_time_rate": request.on_time_rate,
        "weights": weights,
        "formula_version": "synthetic-logreg-inference-v1",
    }
    return PredictionResponse(
        id=uuid4(),
        model_version_id=model.id,
        model_name=model.model_name,
        model_version=model.version,
        target=TARGET_NAME,
        entity_type=request.entity_type,
        entity_id=request.entity_id,
        predicted_probability=Decimal(str(probability)).quantize(Decimal("0.0001")),
        risk_category=category,
        features=feature_payload,
        feature_version=FEATURE_VERSION,
        horizon_days=request.horizon_days,
        validation_scope=model.validation_scope,
        limitations=limitations,
        created_at=datetime.now(UTC),
    )
