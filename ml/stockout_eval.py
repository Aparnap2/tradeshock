"""Chronological evaluation, baselines, calibration, and promotion gate for stockout risk.

All synthetic data and metrics produced here are ``synthetic_validation_only``.
They validate pipeline behaviour (chronological splitting, calibration mechanics,
reproducibility, baseline comparison, and gate enforcement) and must never be
presented as real-world predictive accuracy.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from typing import Any

from ml.stockout import HORIZONS, StockoutInput, rule_based_prediction

MODEL_NAME = "stockout-risk-logreg"
MODEL_VERSION = "0.1.0"
ALGORITHM = "logistic_regression_l2_pure_python"
DATASET_VERSION = "synthetic-stockout-v1"
VALIDATION_SCOPE = "synthetic_validation_only"
SYNTHETIC_BASE_DATE = date(2025, 1, 1)
SYNTHETIC_SEED = 20261225
DEFAULT_SAMPLE_COUNT = 600
SAMPLES_PER_DAY = 6

# Synthetic data-generating coefficients. These define an intentionally learnable
# synthetic signal and are not estimates from real operations.
_TRISK_INTERCEPT = -5.2
_TRISK_SCALE = 2.5
_TRISK_COVERAGE = 0.6
_TRISK_BELOW_REORDER = 1.2
_TRISK_ON_TIME = 2.8
_TRISK_DELAY = 3.5
_TRISK_LEAD_TIME = 0.6
_TRISK_CONCENTRATION = 1.5
_TRISK_SUBSTITUTABLE = -0.8
_TRISK_SEVERITY = 1.4
_HORIZON_OFFSETS = {7: 0.0, 14: 0.10, 30: 0.20}


@dataclass(frozen=True, slots=True)
class StockoutSample:
    """One chronological SKU/context observation with all horizon labels."""

    observation_day: int
    features: StockoutInput
    labels: dict[int, int]  # horizon_days -> 1 if stockout observed within horizon


@dataclass(frozen=True, slots=True)
class PromotionGateConfig:
    threshold: float = 0.5
    min_test_samples: int = 20
    min_recall: float = 0.70
    max_false_alert_rate: float = 0.25
    max_brier_drift: float = 0.10


@dataclass(frozen=True, slots=True)
class CalibrationBucket:
    bucket: str
    sample_count: int
    mean_predicted: float
    observed_rate: float


@dataclass(frozen=True, slots=True)
class EvaluationMetrics:
    precision: float
    recall: float
    false_alert_rate: float
    brier_score: float
    sample_count: int
    threshold: float
    calibration: tuple[CalibrationBucket, ...] = field(default_factory=tuple)


@dataclass(frozen=True, slots=True)
class PromotionDecision:
    promoted: bool
    owner_approved: bool
    reasons: tuple[str, ...]


class _LCG:
    """Small deterministic pseudo-random generator for synthetic data only."""

    def __init__(self, seed: int) -> None:
        self._state = seed & 0xFFFFFFFF

    def uniform(self) -> float:
        self._state = (1664525 * self._state + 1013904223) & 0xFFFFFFFF
        return self._state / 4294967296.0


def _severity_score(active: bool, severity: str) -> float:
    base = {"none": 0.0, "low": 0.3, "medium": 0.65, "high": 1.0, "critical": 1.4}.get(
        severity.lower(), 0.0
    )
    if active and base == 0.0:
        return 0.35
    return base


def _observation_date(observation_day: int) -> date:
    return SYNTHETIC_BASE_DATE + timedelta(days=observation_day)


def _synthetic_snapshot(rng: _LCG, day: int) -> StockoutInput:
    demand = round(6.0 + rng.uniform() * 34.0, 2)
    days_of_supply = round(2.0 + rng.uniform() * 50.0, 2)
    available = round(demand * days_of_supply, 2)
    open_po_qty = 0.0 if rng.uniform() < 0.45 else round(demand * (4.0 + rng.uniform() * 20.0), 2)
    po_offset_days = 2 + int(rng.uniform() * 40.0)
    safety_stock_days = round(3.0 + rng.uniform() * 12.0, 2)
    reorder_point = round(demand * safety_stock_days, 2)
    lead_time_days = round(12.0 + rng.uniform() * 48.0, 1)
    on_time_rate = round(0.65 + rng.uniform() * 0.33, 3)
    delay_rate = max(0.0, min(1.0, (1.0 - on_time_rate) * (0.3 + rng.uniform() * 1.4)))
    shipment_count = 20
    delay_count = round(delay_rate * shipment_count)
    concentration = round(0.2 + rng.uniform() * 0.7, 3)
    severities = ("none", "none", "low", "medium", "high", "critical")
    severity = severities[int(rng.uniform() * len(severities))]
    active_disruption = severity != "none"
    substitutable = rng.uniform() < 0.35
    return StockoutInput(
        available_qty=available,
        avg_daily_demand=demand,
        open_po_qty=open_po_qty,
        next_po_expected_date=_observation_date(day + po_offset_days),
        safety_stock_days=safety_stock_days,
        reorder_point=reorder_point,
        supplier_lead_time_days=lead_time_days,
        supplier_on_time_rate=on_time_rate,
        supplier_delay_count=delay_count,
        supplier_shipment_count=shipment_count,
        supplier_concentration=concentration,
        active_disruption=active_disruption,
        disruption_severity=severity,
        supplier_substitutable=substitutable,
    )


def _true_horizon_probabilities(
    snapshot: StockoutInput,
    observation_day: int,
) -> tuple[float, ...]:
    """Synthetic generating probabilities, monotonic across horizons."""
    reference_date = _observation_date(observation_day)
    probabilities: list[float] = []
    previous = 0.0
    for horizon in HORIZONS:
        features = feature_vector(snapshot, horizon, reference_date=reference_date)
        _, coverage_gap, below_reorder, on_time_gap, delay_rate, lead_time = features[:6]
        concentration, substitutable, severity = features[6:]
        weighted = (
            _TRISK_COVERAGE * coverage_gap
            + _TRISK_BELOW_REORDER * below_reorder
            + _TRISK_ON_TIME * on_time_gap
            + _TRISK_DELAY * delay_rate
            + _TRISK_LEAD_TIME * lead_time
            + _TRISK_CONCENTRATION * (concentration - 0.35)
            + (_TRISK_SUBSTITUTABLE if substitutable > 0.5 else 0.0)
            + _TRISK_SEVERITY * severity
        )
        logit = _TRISK_INTERCEPT + _TRISK_SCALE * weighted + _HORIZON_OFFSETS[horizon]
        probability = _sigmoid(logit)
        probability = max(probability, previous)
        previous = probability
        probabilities.append(probability)
    return tuple(probabilities)


def generate_synthetic_stockout_samples(
    count: int = DEFAULT_SAMPLE_COUNT,
    *,
    seed: int = SYNTHETIC_SEED,
) -> list[StockoutSample]:
    """Generate deterministic synthetic SKU snapshots with nested horizon labels.

    A single uniform draw per snapshot produces labels so that a stockout inside
    7 days implies a stockout inside 14 and 30 days. This is pipeline-validation
    data only and MUST NOT be used to claim real-world predictive accuracy.
    """
    rng = _LCG(seed)
    samples: list[StockoutSample] = []
    for idx in range(count):
        observation_day = idx // SAMPLES_PER_DAY
        snapshot = _synthetic_snapshot(rng, observation_day)
        probabilities = _true_horizon_probabilities(snapshot, observation_day)
        draw = rng.uniform()
        labels = {
            horizon: int(draw < p) for horizon, p in zip(HORIZONS, probabilities, strict=True)
        }
        samples.append(
            StockoutSample(
                observation_day=observation_day,
                features=snapshot,
                labels=labels,
            )
        )
    return samples


def temporal_split(
    samples: list[StockoutSample],
) -> tuple[list[StockoutSample], list[StockoutSample], list[StockoutSample]]:
    """Strict chronological 60/20/20 split sorted by observation day."""
    ordered = sorted(samples, key=lambda s: s.observation_day)
    n = len(ordered)
    train_end = int(n * 0.6)
    val_end = int(n * 0.8)
    train, val, test = ordered[:train_end], ordered[train_end:val_end], ordered[val_end:]
    if train and val:
        assert max(s.observation_day for s in train) <= min(s.observation_day for s in val)
    if val and test:
        assert max(s.observation_day for s in val) <= min(s.observation_day for s in test)
    return train, val, test


def feature_names() -> tuple[str, ...]:
    return (
        "intercept",
        "coverage_gap",
        "below_reorder",
        "on_time_gap",
        "delay_rate",
        "lead_time_scaled",
        "concentration",
        "substitutable",
        "disruption_severity",
    )


def feature_vector(
    snapshot: StockoutInput,
    horizon_days: int,
    *,
    reference_date: date | None = None,
) -> list[float]:
    demand = snapshot.avg_daily_demand
    available = snapshot.available_qty
    coverage_days: float | None = None
    if demand is not None and demand > 0 and available is not None:
        incoming = 0.0
        if (
            reference_date is not None
            and snapshot.open_po_qty is not None
            and snapshot.next_po_expected_date is not None
            and snapshot.next_po_expected_date <= reference_date + timedelta(days=horizon_days)
        ):
            incoming = float(snapshot.open_po_qty)
        coverage_days = (float(available) + incoming) / float(demand)
    coverage_gap = (
        max(-1.0, min(1.0, (horizon_days - coverage_days) / float(horizon_days)))
        if coverage_days is not None
        else 0.0
    )
    below_reorder = (
        1.0
        if snapshot.reorder_point is not None
        and available is not None
        and float(available) < float(snapshot.reorder_point)
        else 0.0
    )
    on_time_gap = (
        max(-0.5, min(1.0, 1.0 - float(snapshot.supplier_on_time_rate)))
        if snapshot.supplier_on_time_rate is not None
        else 0.5
    )
    delay_rate = (
        max(
            0.0,
            min(
                1.0,
                float(snapshot.supplier_delay_count) / float(snapshot.supplier_shipment_count),
            ),
        )
        if snapshot.supplier_delay_count is not None
        and snapshot.supplier_shipment_count
        and snapshot.supplier_shipment_count > 0
        else 0.0
    )
    lead_time = (
        max(0.0, min(90.0, float(snapshot.supplier_lead_time_days))) / 90.0
        if snapshot.supplier_lead_time_days is not None
        else 0.5
    )
    concentration = (
        max(0.0, min(1.0, float(snapshot.supplier_concentration)))
        if snapshot.supplier_concentration is not None
        else 0.5
    )
    substitutable = 1.0 if snapshot.supplier_substitutable is True else 0.0
    return [
        1.0,
        coverage_gap,
        below_reorder,
        on_time_gap,
        delay_rate,
        lead_time,
        concentration,
        substitutable,
        _severity_score(snapshot.active_disruption, snapshot.disruption_severity),
    ]


def _sigmoid(z: float) -> float:
    clamped = max(-30.0, min(30.0, z))
    return 1.0 / (1.0 + math.exp(-clamped))


def _sample_feature_vector(sample: StockoutSample, horizon_days: int) -> list[float]:
    return feature_vector(
        sample.features,
        horizon_days,
        reference_date=_observation_date(sample.observation_day),
    )


def fit_logistic(
    samples: list[StockoutSample],
    horizon_days: int,
    *,
    epochs: int = 350,
    lr: float = 0.35,
    l2: float = 0.001,
) -> list[float]:
    width = len(feature_names())
    weights = [0.0] * width
    if not samples:
        return weights
    n = float(len(samples))
    xs = [_sample_feature_vector(s, horizon_days) for s in samples]
    ys = [float(s.labels[horizon_days]) for s in samples]
    for _ in range(epochs):
        grads = [0.0] * width
        for x, y in zip(xs, ys, strict=True):
            pred = _sigmoid(sum(w * xi for w, xi in zip(weights, x, strict=True)))
            err = pred - y
            for j in range(width):
                grads[j] += err * x[j]
        for j in range(width):
            reg = l2 * weights[j] if j > 0 else 0.0
            weights[j] -= lr * ((grads[j] / n) + reg)
    return weights


def predict_probabilities(
    weights: list[float], samples: list[StockoutSample], horizon_days: int
) -> list[float]:
    return [
        round(
            _sigmoid(
                sum(
                    w * xi
                    for w, xi in zip(weights, _sample_feature_vector(s, horizon_days), strict=True)
                )
            ),
            6,
        )
        for s in samples
    ]


def coverage_rule_probabilities(samples: list[StockoutSample], horizon_days: int) -> list[float]:
    return [
        rule_based_prediction(
            s.features,
            reference_date=_observation_date(s.observation_day),
        )
        .horizons[HORIZONS.index(horizon_days)]
        .probability
        for s in samples
    ]


def compute_metrics(
    labels: list[int], probabilities: list[float], *, threshold: float = 0.5
) -> EvaluationMetrics:
    if len(labels) != len(probabilities):
        raise ValueError("labels and probabilities must have equal length")
    if not labels:
        return EvaluationMetrics(0.0, 0.0, 0.0, 0.0, 0, threshold, ())
    tp = fp = fn = tn = 0
    brier_sum = 0.0
    bucket_specs = (
        ("0.0-0.2", 0.0, 0.2),
        ("0.2-0.4", 0.2, 0.4),
        ("0.4-0.6", 0.4, 0.6),
        ("0.6-0.8", 0.6, 0.8),
        ("0.8-1.0", 0.8, 1.0000001),
    )
    bucket_probs: list[list[float]] = [[] for _ in bucket_specs]
    bucket_labels: list[list[int]] = [[] for _ in bucket_specs]
    for y, p in zip(labels, probabilities, strict=True):
        brier_sum += (p - float(y)) ** 2
        pred = 1 if p >= threshold else 0
        if pred == 1 and y == 1:
            tp += 1
        elif pred == 1 and y == 0:
            fp += 1
        elif pred == 0 and y == 1:
            fn += 1
        else:
            tn += 1
        for idx, (_name, low, high) in enumerate(bucket_specs):
            if low <= p < high:
                bucket_probs[idx].append(p)
                bucket_labels[idx].append(y)
                break
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    far = fp / (fp + tn) if (fp + tn) > 0 else 0.0
    calibration = tuple(
        CalibrationBucket(
            bucket=name,
            sample_count=len(bucket_labels[idx]),
            mean_predicted=round(sum(bucket_probs[idx]) / len(bucket_probs[idx]), 4)
            if bucket_probs[idx]
            else 0.0,
            observed_rate=round(sum(bucket_labels[idx]) / len(bucket_labels[idx]), 4)
            if bucket_labels[idx]
            else 0.0,
        )
        for idx, (name, _low, _high) in enumerate(bucket_specs)
    )
    return EvaluationMetrics(
        precision=round(precision, 4),
        recall=round(recall, 4),
        false_alert_rate=round(far, 4),
        brier_score=round(brier_sum / len(labels), 4),
        sample_count=len(labels),
        threshold=threshold,
        calibration=calibration,
    )


def evaluate_promotion_gate(
    report: dict[str, Any],
    *,
    owner_approved: bool,
    config: PromotionGateConfig | None = None,
) -> PromotionDecision:
    cfg = config or PromotionGateConfig()
    reasons: list[str] = []
    if not owner_approved:
        reasons.append("explicit_owner_approval_required")
    horizons = report.get("horizons")
    if not isinstance(horizons, dict) or not horizons:
        reasons.append("missing_horizon_evaluation")
        return PromotionDecision(False, owner_approved, tuple(reasons))
    for horizon in HORIZONS:
        key = f"{horizon}d"
        horizon_report = horizons.get(key)
        if not isinstance(horizon_report, dict):
            reasons.append(f"{key}:missing_evaluation")
            continue
        test = horizon_report.get("test")
        validation = horizon_report.get("validation")
        historical = horizon_report.get("baseline_historical")
        coverage = horizon_report.get("baseline_coverage_rule")
        if not all(isinstance(x, dict) for x in (test, validation, historical, coverage)):
            reasons.append(f"{key}:incomplete_metrics")
            continue
        assert isinstance(test, dict)
        assert isinstance(validation, dict)
        assert isinstance(historical, dict)
        assert isinstance(coverage, dict)
        sample_count = int(test.get("sample_count", 0))
        if sample_count < cfg.min_test_samples:
            reasons.append(f"{key}:insufficient_test_samples:{sample_count}")
        brier = float(test.get("brier_score", 1.0))
        hist_brier = float(historical.get("brier_score", 1.0))
        cov_brier = float(coverage.get("brier_score", 1.0))
        if not brier < hist_brier:
            reasons.append(f"{key}:not_better_than_historical_baseline_brier")
        if not brier < cov_brier:
            reasons.append(f"{key}:not_better_than_coverage_rule_brier")
        if float(test.get("recall", 0.0)) < cfg.min_recall:
            reasons.append(f"{key}:recall_below_threshold")
        if float(test.get("false_alert_rate", 1.0)) > cfg.max_false_alert_rate:
            reasons.append(f"{key}:false_alert_rate_above_threshold")
        drift = brier - float(validation.get("brier_score", 1.0))
        if drift > cfg.max_brier_drift:
            reasons.append(f"{key}:brier_drift_above_threshold:{round(drift, 4)}")
    return PromotionDecision(
        promoted=not reasons,
        owner_approved=owner_approved,
        reasons=tuple(reasons),
    )


def _metrics_payload(metrics: EvaluationMetrics) -> dict[str, Any]:
    payload = asdict(metrics)
    payload["calibration"] = [asdict(bucket) for bucket in metrics.calibration]
    return payload


def run_stockout_evaluation(
    *,
    owner_approved: bool = False,
    config: PromotionGateConfig | None = None,
    sample_count: int = DEFAULT_SAMPLE_COUNT,
) -> dict[str, Any]:
    """Run deterministic chronological evaluation and promotion-gate check."""
    samples = generate_synthetic_stockout_samples(sample_count)
    train, val, test = temporal_split(samples)
    horizons_report: dict[str, Any] = {}
    weights_by_horizon: dict[str, list[float]] = {}
    for horizon in HORIZONS:
        key = f"{horizon}d"
        train_rate = sum(s.labels[horizon] for s in train) / len(train) if train else 0.0
        historical_val = [float(train_rate) for _ in val]
        historical_test = [float(train_rate) for _ in test]
        coverage_val = coverage_rule_probabilities(val, horizon)
        coverage_test = coverage_rule_probabilities(test, horizon)
        weights = fit_logistic(train, horizon)
        weights_by_horizon[key] = [round(w, 6) for w in weights]
        candidate_val = predict_probabilities(weights, val, horizon)
        candidate_test = predict_probabilities(weights, test, horizon)
        val_labels = [s.labels[horizon] for s in val]
        test_labels = [s.labels[horizon] for s in test]
        horizons_report[key] = {
            "horizon_days": horizon,
            "train_positive_rate": round(train_rate, 4),
            "validation": _metrics_payload(compute_metrics(val_labels, candidate_val)),
            "test": _metrics_payload(compute_metrics(test_labels, candidate_test)),
            "baseline_historical": _metrics_payload(compute_metrics(test_labels, historical_test)),
            "baseline_coverage_rule": _metrics_payload(compute_metrics(test_labels, coverage_test)),
            "baseline_historical_validation": _metrics_payload(
                compute_metrics(val_labels, historical_val)
            ),
            "baseline_coverage_rule_validation": _metrics_payload(
                compute_metrics(val_labels, coverage_val)
            ),
        }
    report: dict[str, Any] = {
        "model_name": MODEL_NAME,
        "version": MODEL_VERSION,
        "algorithm": ALGORITHM,
        "validation_scope": VALIDATION_SCOPE,
        "dataset_version": DATASET_VERSION,
        "feature_names": list(feature_names()),
        "split_sizes": {
            "train": len(train),
            "validation": len(val),
            "test": len(test),
        },
        "chronology": {
            "train_last_observation_day": (
                max(s.observation_day for s in train) if train else None
            ),
            "validation_first_observation_day": (
                min(s.observation_day for s in val) if val else None
            ),
            "validation_last_observation_day": (
                max(s.observation_day for s in val) if val else None
            ),
            "test_first_observation_day": (min(s.observation_day for s in test) if test else None),
        },
        "horizons": horizons_report,
        "model_parameters": {"weights_by_horizon": weights_by_horizon},
        "limitations": [
            "Trained and evaluated strictly on synthetic data - NOT real predictive accuracy.",
            "Synthetic fixtures validate leakage prevention, reproducibility, calibration "
            "mechanics, and promotion-gate enforcement only.",
            "Promoted synthetic models remain labelled synthetic_validation_only and require "
            "explicit owner approval.",
        ],
    }
    cfg = config or PromotionGateConfig()
    decision = evaluate_promotion_gate(report, owner_approved=owner_approved, config=cfg)
    report["promotion_gate"] = {
        "owner_approved": owner_approved,
        "passed": decision.promoted,
        "reasons": list(decision.reasons),
        "thresholds": asdict(cfg),
    }
    return report
