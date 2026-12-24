"""Phase 8 scoped ML pipeline: pure-Python baseline + calibrated logistic regression.

ALL evaluations produced by ``run_synthetic_delay_experiment`` are strictly
labelled ``synthetic_validation_only`` and MUST NEVER be represented as real
predictive accuracy.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class DeliverySample:
    """Single historical or synthetic delivery record for time-aware splitting."""

    period_index: int
    supplier_tier: str
    event_type: str
    lead_time_days: float
    historical_on_time_rate: float
    active_disruption: int
    late_delivery_label: int  # 1 = late, 0 = on time
    is_synthetic: bool = True


@dataclass(frozen=True, slots=True)
class EvaluationMetrics:
    precision: float
    recall: float
    false_alert_rate: float
    brier_score: float
    sample_count: int


def generate_synthetic_delivery_samples(count: int = 120) -> list[DeliverySample]:
    """Generate deterministic, explicitly synthetic delivery observations."""
    samples: list[DeliverySample] = []
    tiers = ("critical", "high", "medium")
    event_types = ("logistics", "weather", "none")
    for idx in range(count):
        tier = tiers[idx % len(tiers)]
        ev = event_types[(idx // 2) % len(event_types)]
        disrupted = 1 if ev != "none" else 0
        lead_time = float(12 + (idx % 25) + disrupted * 10)
        on_time = round(0.96 - (idx % 5) * 0.04, 2)
        risk_score = (lead_time / 45.0) + (1.0 - on_time) * 2.0 + disrupted * 0.45
        label = 1 if risk_score >= 1.25 else 0
        samples.append(
            DeliverySample(
                period_index=idx // 10,
                supplier_tier=tier,
                event_type=ev,
                lead_time_days=lead_time,
                historical_on_time_rate=on_time,
                active_disruption=disrupted,
                late_delivery_label=label,
                is_synthetic=True,
            )
        )
    return samples


def temporal_split(
    samples: list[DeliverySample],
) -> tuple[list[DeliverySample], list[DeliverySample], list[DeliverySample]]:
    """Strict time-aware 60/20/20 split ordered by ``period_index`` (no leakage)."""
    ordered = sorted(samples, key=lambda s: s.period_index)
    n = len(ordered)
    train_end = int(n * 0.6)
    val_end = int(n * 0.8)
    return ordered[:train_end], ordered[train_end:val_end], ordered[val_end:]


def _features(s: DeliverySample) -> list[float]:
    return [
        1.0,
        s.lead_time_days / 50.0,
        1.0 - s.historical_on_time_rate,
        float(s.active_disruption),
    ]


def _sigmoid(z: float) -> float:
    clamped = max(-30.0, min(30.0, z))
    return 1.0 / (1.0 + math.exp(-clamped))


def fit_logistic_model(
    train: list[DeliverySample], *, epochs: int = 200, lr: float = 0.2
) -> list[float]:
    """Fit a transparent L2-regularized logistic regression model with pure Python."""
    weights = [0.0, 0.0, 0.0, 0.0]
    if not train:
        return weights
    n = float(len(train))
    for _ in range(epochs):
        grads = [0.0, 0.0, 0.0, 0.0]
        for s in train:
            x = _features(s)
            pred = _sigmoid(sum(w * xi for w, xi in zip(weights, x, strict=True)))
            err = pred - float(s.late_delivery_label)
            for j in range(4):
                grads[j] += err * x[j]
        for j in range(4):
            reg = 0.01 * weights[j] if j > 0 else 0.0
            weights[j] -= lr * ((grads[j] / n) + reg)
    return weights


def predict_probability(weights: list[float], sample: DeliverySample) -> float:
    """Return calibrated-style probability estimate for ``late_delivery_label == 1``."""
    x = _features(sample)
    return round(_sigmoid(sum(w * xi for w, xi in zip(weights, x, strict=True))), 4)


def evaluate_predictions(
    samples: list[DeliverySample], probs: list[float], *, threshold: float = 0.5
) -> EvaluationMetrics:
    """Compute precision, recall, false-alert rate, and Brier score."""
    if not samples:
        return EvaluationMetrics(0.0, 0.0, 0.0, 0.0, 0)
    tp = fp = fn = tn = 0
    brier_sum = 0.0
    for s, p in zip(samples, probs, strict=True):
        y = s.late_delivery_label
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
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    far = fp / (fp + tn) if (fp + tn) > 0 else 0.0
    return EvaluationMetrics(
        precision=round(precision, 4),
        recall=round(recall, 4),
        false_alert_rate=round(far, 4),
        brier_score=round(brier_sum / len(samples), 4),
        sample_count=len(samples),
    )


def run_synthetic_delay_experiment() -> dict[str, Any]:
    """Run reproducible baseline + logistic regression benchmark on synthetic data."""
    samples = generate_synthetic_delivery_samples(120)
    train, val, test = temporal_split(samples)
    train_rate = sum(s.late_delivery_label for s in train) / max(1, len(train))
    baseline_probs = [train_rate for _ in test]
    baseline_metrics = evaluate_predictions(test, baseline_probs)

    weights = fit_logistic_model(train)
    val_probs = [predict_probability(weights, s) for s in val]
    test_probs = [predict_probability(weights, s) for s in test]
    val_metrics = evaluate_predictions(val, val_probs)
    test_metrics = evaluate_predictions(test, test_probs)

    drift_lead_time = round(
        (sum(s.lead_time_days for s in test) / len(test))
        - (sum(s.lead_time_days for s in train) / len(train)),
        2,
    )

    return {
        "model_name": "supplier-delay-logreg",
        "version": "0.1.0",
        "algorithm": "logistic_regression_l2_pure_python",
        "validation_scope": "synthetic_validation_only",
        "dataset_version": "synthetic-deliveries-v1",
        "baseline": {
            "precision": baseline_metrics.precision,
            "recall": baseline_metrics.recall,
            "false_alert_rate": baseline_metrics.false_alert_rate,
            "brier_score": baseline_metrics.brier_score,
        },
        "validation": {
            "precision": val_metrics.precision,
            "recall": val_metrics.recall,
            "false_alert_rate": val_metrics.false_alert_rate,
            "brier_score": val_metrics.brier_score,
        },
        "test": {
            "precision": test_metrics.precision,
            "recall": test_metrics.recall,
            "false_alert_rate": test_metrics.false_alert_rate,
            "brier_score": test_metrics.brier_score,
        },
        "drift_check": {"lead_time_mean_delta_days": drift_lead_time},
        "weights": [round(w, 4) for w in weights],
        "limitations": [
            "Trained and evaluated strictly on synthetic data - NOT real predictive accuracy.",
            (
                "Temporal holdout contains 24 synthetic rows; "
                "real customer history required before promotion."
            ),
            "Candidate models require explicit human approval before promotion.",
        ],
    }
