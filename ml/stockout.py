"""Deterministic SKU stockout-risk engine for 7/14/30-day horizons.

Rule-based fallback scores are always explicitly labelled ``rule_based_fallback``
with ``validation_scope = unvalidated_fallback``. Synthetic evaluation may
validate pipeline mechanics only and never establishes real-world accuracy.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, timedelta

HORIZONS: tuple[int, int, int] = (7, 14, 30)
RULE_MODEL_NAME = "coverage-rule-fallback"
RULE_MODEL_VERSION = "fallback-v1"
RULE_VALIDATION_SCOPE = "unvalidated_fallback"

TRACKED_INPUTS: tuple[str, ...] = (
    "available_qty",
    "avg_daily_demand",
    "open_po_qty",
    "next_po_expected_date",
    "safety_stock_days",
    "supplier_lead_time_days",
    "supplier_on_time_rate",
    "supplier_delay_count",
    "supplier_shipment_count",
    "supplier_concentration",
    "supplier_substitutable",
)


@dataclass(frozen=True, slots=True)
class StockoutInput:
    """Tenant-scoped SKU/context snapshot used for stockout risk scoring."""

    available_qty: float | None
    avg_daily_demand: float | None
    open_po_qty: float | None
    next_po_expected_date: date | None
    safety_stock_days: float | None
    reorder_point: float | None
    supplier_lead_time_days: float | None
    supplier_on_time_rate: float | None
    supplier_delay_count: int | None
    supplier_shipment_count: int | None
    supplier_concentration: float | None
    active_disruption: bool = False
    disruption_severity: str = "none"
    supplier_substitutable: bool | None = None


@dataclass(frozen=True, slots=True)
class FeatureContribution:
    feature: str
    contribution: float
    value: float | None


@dataclass(frozen=True, slots=True)
class HorizonPrediction:
    horizon_days: int
    probability: float
    risk_category: str
    contributions: tuple[FeatureContribution, ...]


@dataclass(frozen=True, slots=True)
class StockoutPrediction:
    horizons: tuple[HorizonPrediction, ...]
    model_name: str
    model_version: str
    prediction_mode: str
    validation_scope: str
    missing_inputs: tuple[str, ...]
    data_quality_score: float
    confidence: str
    limitations: tuple[str, ...]


def risk_category(probability: float) -> str:
    if probability >= 0.80:
        return "critical"
    if probability >= 0.60:
        return "high"
    if probability >= 0.35:
        return "medium"
    return "low"


def _sigmoid(value: float) -> float:
    clamped = max(-30.0, min(30.0, value))
    return 1.0 / (1.0 + math.exp(-clamped))


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def missing_inputs_for(snapshot: StockoutInput) -> list[str]:
    """Return sorted missing input names; never silently substitute defaults."""
    missing: list[str] = []
    for name in (
        "available_qty",
        "avg_daily_demand",
        "open_po_qty",
        "safety_stock_days",
        "supplier_lead_time_days",
        "supplier_on_time_rate",
        "supplier_concentration",
        "supplier_substitutable",
    ):
        if getattr(snapshot, name) is None:
            missing.append(name)
    if (
        snapshot.open_po_qty is not None
        and snapshot.open_po_qty > 0
        and snapshot.next_po_expected_date is None
    ):
        missing.append("next_po_expected_date")
    if (
        snapshot.supplier_delay_count is None
        or snapshot.supplier_shipment_count is None
        or snapshot.supplier_shipment_count <= 0
    ):
        missing.append("delay_history")
    if snapshot.avg_daily_demand is not None and snapshot.avg_daily_demand <= 0:
        missing.append("positive_avg_daily_demand")
    return sorted(set(missing))


def _incoming_by_horizon(
    snapshot: StockoutInput, reference_date: date, horizon_days: int
) -> float | None:
    """Open PO quantity expected inside the horizon; missing dates are not guessed."""
    if snapshot.open_po_qty is None:
        return None
    if snapshot.open_po_qty <= 0:
        return 0.0
    if snapshot.next_po_expected_date is None:
        return 0.0
    if snapshot.next_po_expected_date <= reference_date + timedelta(days=horizon_days):
        return snapshot.open_po_qty
    return 0.0


def _severity_score(active: bool, severity: str) -> float:
    normalized = severity.lower()
    table = {
        "none": 0.0,
        "low": 0.35,
        "medium": 0.65,
        "high": 0.95,
        "critical": 1.35,
    }
    score = table.get(normalized, 0.0)
    if active and normalized == "none":
        score = 0.35
    return score


def _coverage_score(
    snapshot: StockoutInput,
    reference_date: date,
    horizon_days: int,
) -> tuple[float, float | None]:
    """Return (logit contribution, coverage_days)."""
    if snapshot.available_qty is None or snapshot.avg_daily_demand is None:
        # Do not fabricate coverage when core inputs are absent.
        return 0.45, None
    demand = _clamp(float(snapshot.avg_daily_demand), 0.01, 1_000_000.0)
    incoming = _incoming_by_horizon(snapshot, reference_date, horizon_days)
    available = float(snapshot.available_qty)
    expected_incoming = incoming if incoming is not None else 0.0
    coverage_days = max(0.0, (available + expected_incoming) / demand)
    gap_ratio = _clamp((horizon_days - coverage_days) / float(horizon_days), -1.0, 1.0)
    coverage_contribution = 3.0 * gap_ratio
    if coverage_days <= 0:
        coverage_contribution += 0.8
    return coverage_contribution, coverage_days


def _contribution(
    name: str,
    contribution: float,
    value: float | None = None,
) -> FeatureContribution:
    return FeatureContribution(
        feature=name,
        contribution=round(contribution, 4),
        value=None if value is None else round(float(value), 4),
    )


def rule_based_prediction(
    snapshot: StockoutInput,
    *,
    reference_date: date | None = None,
) -> StockoutPrediction:
    """Deterministically score 7/14/30-day stockout probability with explanations."""
    ref = reference_date or date.today()
    missing = missing_inputs_for(snapshot)
    severity_score = _severity_score(snapshot.active_disruption, snapshot.disruption_severity)

    # Static context terms applied to each horizon.
    on_time_term = 0.0
    if snapshot.supplier_on_time_rate is not None:
        on_time_term = _clamp(1.0 - float(snapshot.supplier_on_time_rate), -0.5, 1.0) * 1.1
    delay_rate: float | None = None
    if (
        snapshot.supplier_delay_count is not None
        and snapshot.supplier_shipment_count is not None
        and snapshot.supplier_shipment_count > 0
    ):
        delay_rate = _clamp(
            float(snapshot.supplier_delay_count) / float(snapshot.supplier_shipment_count),
            0.0,
            1.0,
        )
    delay_term = 0.9 * delay_rate if delay_rate is not None else 0.0
    lead_term = 0.0
    if snapshot.supplier_lead_time_days is not None:
        lead_term = _clamp(float(snapshot.supplier_lead_time_days), 0.0, 90.0) / 90.0 * 0.8
    concentration_term = (
        _clamp(float(snapshot.supplier_concentration), 0.0, 1.0) * 0.5
        if snapshot.supplier_concentration is not None
        else 0.0
    )
    substitutability_term = 0.0
    if snapshot.supplier_substitutable is True:
        substitutability_term = -0.35
    elif snapshot.supplier_substitutable is False:
        substitutability_term = 0.25
    disruption_term = severity_score + (0.2 if snapshot.active_disruption else 0.0)

    horizon_predictions: list[HorizonPrediction] = []
    previous_probability = 0.0
    for horizon_days in HORIZONS:
        coverage_contrib, coverage_days = _coverage_score(snapshot, ref, horizon_days)
        base = -1.35
        safety_term = 0.0
        if (
            snapshot.safety_stock_days is not None
            and coverage_days is not None
            and coverage_days < float(snapshot.safety_stock_days)
        ):
            safety_term = 0.55
        reorder_term = 0.0
        if snapshot.reorder_point is not None and snapshot.available_qty is not None:
            if float(snapshot.available_qty) < float(snapshot.reorder_point):
                reorder_term = 0.45
            else:
                reorder_term = -0.15
        terms = (
            _contribution("coverage_gap", coverage_contrib, coverage_days),
            _contribution("safety_stock_buffer", safety_term, snapshot.safety_stock_days),
            _contribution("reorder_point", reorder_term, snapshot.reorder_point),
            _contribution("supplier_on_time", on_time_term, snapshot.supplier_on_time_rate),
            _contribution("supplier_delay_rate", delay_term, delay_rate),
            _contribution("supplier_lead_time", lead_term, snapshot.supplier_lead_time_days),
            _contribution(
                "supplier_concentration", concentration_term, snapshot.supplier_concentration
            ),
            _contribution(
                "supplier_substitutable",
                substitutability_term,
                1.0
                if snapshot.supplier_substitutable is True
                else 0.0
                if snapshot.supplier_substitutable is False
                else None,
            ),
            _contribution("disruption", disruption_term, severity_score),
        )
        logit = base + sum(term.contribution for term in terms)
        probability = round(_sigmoid(logit), 4)
        # Enforce monotonic horizon probabilities even after rounding.
        probability = max(probability, previous_probability)
        previous_probability = probability
        horizon_predictions.append(
            HorizonPrediction(
                horizon_days=horizon_days,
                probability=probability,
                risk_category=risk_category(probability),
                contributions=terms,
            )
        )

    missing_ratio = min(1.0, len(missing) / float(len(TRACKED_INPUTS)))
    data_quality_score = round(max(0.0, 1.0 - missing_ratio), 2)
    confidence = "medium" if data_quality_score >= 0.85 else "low"
    limitations = [
        "Deterministic coverage-rule fallback; no promoted stockout model is available.",
        "Rule scores are not validated predictions of real-world stockout outcomes.",
        "Missing inventory, demand, PO, or supplier history lowers confidence rather than "
        "inventing values.",
    ]
    if missing:
        limitations.append(f"Missing inputs: {', '.join(missing)}.")
    return StockoutPrediction(
        horizons=tuple(horizon_predictions),
        model_name=RULE_MODEL_NAME,
        model_version=RULE_MODEL_VERSION,
        prediction_mode="rule_based_fallback",
        validation_scope=RULE_VALIDATION_SCOPE,
        missing_inputs=tuple(missing),
        data_quality_score=data_quality_score,
        confidence=confidence,
        limitations=tuple(limitations),
    )
