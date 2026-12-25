"""Stockout prediction inference: promoted synthetic model or deterministic fallback."""

from __future__ import annotations

import math
from datetime import UTC, date, datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from tradeshock_contracts.intelligence import (
    StockoutFeatureContribution,
    StockoutPredictionRequest,
    StockoutPredictionResponse,
)
from tradeshock_database.lifecycle_models import MLModelVersionModel
from tradeshock_domain.errors import ConflictError, NotFoundError

if TYPE_CHECKING:
    from ml.stockout import StockoutInput, StockoutPrediction

STOCKOUT_MODEL_NAME = "stockout-risk-logreg"
HORIZON_KEYS: tuple[tuple[int, str], ...] = ((7, "7d"), (14, "14d"), (30, "30d"))


def _ensure_ml_path() -> None:
    import sys
    from pathlib import Path

    repo_root = str(Path(__file__).resolve().parents[4])
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)


def _sigmoid(value: float) -> float:
    clamped = max(-30.0, min(30.0, value))
    return 1.0 / (1.0 + math.exp(-clamped))


def _snapshot_from_request(request: StockoutPredictionRequest) -> StockoutInput:
    _ensure_ml_path()
    from ml.stockout import StockoutInput

    return StockoutInput(
        available_qty=request.available_qty,
        avg_daily_demand=request.avg_daily_demand,
        open_po_qty=request.open_po_qty,
        next_po_expected_date=request.next_po_expected_date,
        safety_stock_days=request.safety_stock_days,
        reorder_point=request.reorder_point,
        supplier_lead_time_days=request.supplier_lead_time_days,
        supplier_on_time_rate=request.supplier_on_time_rate,
        supplier_delay_count=request.supplier_delay_count,
        supplier_shipment_count=request.supplier_shipment_count,
        supplier_concentration=request.supplier_concentration,
        active_disruption=request.active_disruption,
        disruption_severity=request.disruption_severity,
        supplier_substitutable=request.supplier_substitutable,
    )


def _input_quality(snapshot: StockoutInput) -> tuple[list[str], float, str]:
    _ensure_ml_path()
    from ml.stockout import TRACKED_INPUTS, missing_inputs_for

    missing = missing_inputs_for(snapshot)
    quality = round(max(0.0, 1.0 - len(missing) / float(len(TRACKED_INPUTS))), 2)
    confidence = "medium" if quality >= 0.85 else "low"
    return missing, quality, confidence


def _weights_for_model(model: MLModelVersionModel) -> dict[int, list[float]] | None:
    _ensure_ml_path()
    from ml.stockout_eval import feature_names

    metrics: Any = model.metrics
    if not isinstance(metrics, dict):
        return None
    parameters = metrics.get("model_parameters")
    if not isinstance(parameters, dict):
        return None
    by_horizon = parameters.get("weights_by_horizon")
    if not isinstance(by_horizon, dict):
        return None
    expected_width = len(feature_names())
    parsed: dict[int, list[float]] = {}
    for horizon, key in HORIZON_KEYS:
        raw = by_horizon.get(key)
        if not isinstance(raw, list) or len(raw) != expected_width:
            return None
        try:
            parsed[horizon] = [float(value) for value in raw]
        except (TypeError, ValueError):
            return None
    return parsed


async def select_stockout_model(
    session: AsyncSession,
    tenant_id: UUID,
    requested_model_id: UUID | None,
) -> MLModelVersionModel | None:
    if requested_model_id is not None:
        model = (
            await session.execute(
                select(MLModelVersionModel).where(
                    MLModelVersionModel.id == requested_model_id,
                    MLModelVersionModel.tenant_id == tenant_id,
                )
            )
        ).scalar_one_or_none()
        if model is None:
            raise NotFoundError("Model version not found.")
        if model.model_name != STOCKOUT_MODEL_NAME:
            raise ConflictError("Model version is not a stockout risk model.")
        if model.status != "promoted":
            raise ConflictError("Model version must be promoted before predictions can use it.")
        return model
    return (
        await session.execute(
            select(MLModelVersionModel)
            .where(
                MLModelVersionModel.tenant_id == tenant_id,
                MLModelVersionModel.model_name == STOCKOUT_MODEL_NAME,
                MLModelVersionModel.status == "promoted",
            )
            .order_by(
                MLModelVersionModel.promoted_at.desc(),
                MLModelVersionModel.created_at.desc(),
            )
            .limit(1)
        )
    ).scalar_one_or_none()


def _fallback_response(
    request: StockoutPredictionRequest,
    snapshot: StockoutInput,
    reference_date: date,
    predicted_at: datetime,
    extra_limitation: str | None = None,
) -> StockoutPredictionResponse:
    _ensure_ml_path()
    from ml.stockout import rule_based_prediction

    prediction: StockoutPrediction = rule_based_prediction(snapshot, reference_date=reference_date)
    by_horizon = {item.horizon_days: item for item in prediction.horizons}
    contributions = {
        f"{item.horizon_days}d": [
            StockoutFeatureContribution(
                feature=contribution.feature,
                contribution=contribution.contribution,
                value=contribution.value,
            )
            for contribution in item.contributions
        ]
        for item in prediction.horizons
    }
    limitations = list(prediction.limitations)
    if extra_limitation is not None:
        limitations.insert(0, extra_limitation)
    return StockoutPredictionResponse(
        id=uuid4(),
        model_version_id=None,
        sku_id=request.sku_id,
        horizon_7d_probability=by_horizon[7].probability,
        horizon_14d_probability=by_horizon[14].probability,
        horizon_30d_probability=by_horizon[30].probability,
        horizon_7d_risk=by_horizon[7].risk_category,
        horizon_14d_risk=by_horizon[14].risk_category,
        horizon_30d_risk=by_horizon[30].risk_category,
        feature_contributions=contributions,
        model_name=prediction.model_name,
        model_version=prediction.model_version,
        prediction_mode=prediction.prediction_mode,
        validation_scope=prediction.validation_scope,
        predicted_at=predicted_at,
        missing_inputs=list(prediction.missing_inputs),
        data_quality_score=prediction.data_quality_score,
        confidence=prediction.confidence,
        limitations=limitations,
    )


def _model_response(
    model: MLModelVersionModel,
    weights: dict[int, list[float]],
    request: StockoutPredictionRequest,
    snapshot: StockoutInput,
    reference_date: date,
    predicted_at: datetime,
) -> StockoutPredictionResponse:
    _ensure_ml_path()
    from ml.stockout import risk_category
    from ml.stockout_eval import feature_names, feature_vector

    names = feature_names()
    missing, quality, confidence = _input_quality(snapshot)
    horizon_probabilities: dict[int, float] = {}
    horizon_risks: dict[int, str] = {}
    contributions: dict[str, list[StockoutFeatureContribution]] = {}
    previous = 0.0
    for horizon, key in HORIZON_KEYS:
        vector = feature_vector(snapshot, horizon, reference_date=reference_date)
        horizon_weights = weights[horizon]
        probability = round(
            _sigmoid(sum(w * value for w, value in zip(horizon_weights, vector, strict=True))),
            4,
        )
        probability = max(probability, previous)
        previous = probability
        horizon_probabilities[horizon] = probability
        horizon_risks[horizon] = risk_category(probability)
        contributions[key] = [
            StockoutFeatureContribution(
                feature=name,
                contribution=round(weight * value, 4),
                value=round(value, 4),
            )
            for name, weight, value in zip(names, horizon_weights, vector, strict=True)
        ]
    limitations = list(model.limitations) if isinstance(model.limitations, list) else []
    if missing:
        limitations.append(f"Missing inputs: {', '.join(missing)}.")
    return StockoutPredictionResponse(
        id=uuid4(),
        model_version_id=model.id,
        sku_id=request.sku_id,
        horizon_7d_probability=horizon_probabilities[7],
        horizon_14d_probability=horizon_probabilities[14],
        horizon_30d_probability=horizon_probabilities[30],
        horizon_7d_risk=horizon_risks[7],
        horizon_14d_risk=horizon_risks[14],
        horizon_30d_risk=horizon_risks[30],
        feature_contributions=contributions,
        model_name=model.model_name,
        model_version=model.version,
        prediction_mode="promoted_model",
        validation_scope=model.validation_scope,
        predicted_at=predicted_at,
        missing_inputs=missing,
        data_quality_score=quality,
        confidence=confidence,
        limitations=limitations,
    )


async def predict_stockout(
    session: AsyncSession,
    tenant_id: UUID,
    request: StockoutPredictionRequest,
) -> StockoutPredictionResponse:
    """Predict 7/14/30-day stockout risk, falling back when no model is promoted."""
    predicted_at = datetime.now(UTC)
    reference_date = request.reference_date or predicted_at.date()
    snapshot = _snapshot_from_request(request)
    model = await select_stockout_model(session, tenant_id, request.model_id)
    if model is None:
        return _fallback_response(request, snapshot, reference_date, predicted_at)
    weights = _weights_for_model(model)
    if weights is None:
        return _fallback_response(
            request,
            snapshot,
            reference_date,
            predicted_at,
            extra_limitation=(
                "Promoted stockout model parameters are invalid; deterministic "
                "coverage-rule fallback was used."
            ),
        )
    return _model_response(model, weights, request, snapshot, reference_date, predicted_at)
