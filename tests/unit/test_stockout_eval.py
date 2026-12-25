"""Stockout risk evaluation, baselines, calibration, and promotion-gate tests."""

from __future__ import annotations

import copy
from datetime import date

import ml.stockout_eval as eval_module
import pytest
from ml.stockout import StockoutInput
from ml.stockout_eval import (
    VALIDATION_SCOPE,
    PromotionGateConfig,
    StockoutSample,
    compute_metrics,
    evaluate_promotion_gate,
    feature_names,
    feature_vector,
    generate_synthetic_stockout_samples,
    run_stockout_evaluation,
    temporal_split,
)


def _snapshot(**overrides: object) -> StockoutInput:
    values: dict[str, object] = {
        "available_qty": 100.0,
        "avg_daily_demand": 10.0,
        "open_po_qty": 100.0,
        "next_po_expected_date": date(2025, 1, 15),
        "safety_stock_days": 7.0,
        "reorder_point": 70.0,
        "supplier_lead_time_days": 20.0,
        "supplier_on_time_rate": 0.9,
        "supplier_delay_count": 1,
        "supplier_shipment_count": 10,
        "supplier_concentration": 0.7,
        "active_disruption": True,
        "disruption_severity": "high",
        "supplier_substitutable": False,
    }
    values.update(overrides)
    return StockoutInput(**values)  # type: ignore[arg-type]


def test_synthetic_samples_are_deterministic_and_nested() -> None:
    first = generate_synthetic_stockout_samples(60)
    second = generate_synthetic_stockout_samples(60)
    assert first == second
    assert len(first) == 60
    for sample in first:
        assert sample.labels[7] <= sample.labels[14] <= sample.labels[30]
        assert all(value in (0, 1) for value in sample.labels.values())
    other_seed = generate_synthetic_stockout_samples(60, seed=7)
    assert other_seed != first


def test_temporal_split_is_strictly_chronological() -> None:
    samples = generate_synthetic_stockout_samples(120)
    shuffled = list(reversed(samples))
    train, val, test = temporal_split(shuffled)
    assert (len(train), len(val), len(test)) == (72, 24, 24)
    assert max(s.observation_day for s in train) < min(s.observation_day for s in val)
    assert max(s.observation_day for s in val) < min(s.observation_day for s in test)
    combined = train + val + test
    assert len(combined) == len(samples)
    assert [s.observation_day for s in combined] == sorted(s.observation_day for s in samples)


def test_feature_vector_accounts_for_po_arrival_and_missing_dates() -> None:
    snapshot = _snapshot(available_qty=70.0, avg_daily_demand=10.0)
    reference = date(2025, 1, 1)
    features = feature_names()
    day7 = feature_vector(snapshot, 7, reference_date=reference)
    day14 = feature_vector(snapshot, 14, reference_date=reference)
    assert len(day7) == len(features) == len(day14)
    gap_index = features.index("coverage_gap")
    # PO expected day 14 arrives inside 14 days; without it coverage is 7 days.
    assert day14[gap_index] < 0.0
    assert day7[gap_index] == 0.0
    # A PO with no expected date is never assumed to arrive inside the horizon.
    missing_date = _snapshot(
        available_qty=70.0,
        avg_daily_demand=10.0,
        open_po_qty=100.0,
        next_po_expected_date=None,
    )
    no_date_features = feature_vector(missing_date, 14, reference_date=reference)
    assert no_date_features[gap_index] > day14[gap_index]
    # A PO expected after the horizon is not counted yet.
    later_po = _snapshot(
        available_qty=70.0,
        avg_daily_demand=10.0,
        open_po_qty=100.0,
        next_po_expected_date=date(2025, 2, 1),
    )
    later_features = feature_vector(later_po, 14, reference_date=reference)
    assert later_features[gap_index] > day14[gap_index]


def test_compute_metrics_exact_confusion_brier_and_calibration() -> None:
    perfect = compute_metrics([1, 1, 0, 0], [0.9, 0.6, 0.4, 0.1])
    assert perfect.precision == 1.0
    assert perfect.recall == 1.0
    assert perfect.false_alert_rate == 0.0
    assert perfect.sample_count == 4
    # (0.1^2 + 0.4^2 + 0.4^2 + 0.1^2) / 4 = 0.085
    assert perfect.brier_score == 0.085
    buckets = {bucket.bucket: bucket for bucket in perfect.calibration}
    assert buckets["0.0-0.2"].sample_count == 1
    assert buckets["0.0-0.2"].mean_predicted == 0.1
    assert buckets["0.0-0.2"].observed_rate == 0.0
    assert buckets["0.2-0.4"].sample_count == 0
    assert buckets["0.2-0.4"].mean_predicted == 0.0
    # Bucket boundaries are inclusive at the lower bound.
    assert buckets["0.4-0.6"].sample_count == 1
    assert buckets["0.4-0.6"].observed_rate == 0.0
    assert buckets["0.6-0.8"].sample_count == 1
    assert buckets["0.6-0.8"].observed_rate == 1.0
    assert buckets["0.8-1.0"].sample_count == 1
    assert buckets["0.8-1.0"].mean_predicted == 0.9
    assert buckets["0.8-1.0"].observed_rate == 1.0

    errors = compute_metrics([1, 0], [0.4, 0.6])
    assert errors.precision == 0.0
    assert errors.recall == 0.0
    assert errors.false_alert_rate == 1.0
    assert errors.brier_score == 0.36

    assert compute_metrics([], []).sample_count == 0
    with pytest.raises(ValueError):
        compute_metrics([1], [0.5, 0.5])


def test_evaluation_report_is_synthetic_labelled_and_passes_gate() -> None:
    report = run_stockout_evaluation(owner_approved=True)
    assert report["validation_scope"] == VALIDATION_SCOPE
    assert report["split_sizes"] == {"train": 360, "validation": 120, "test": 120}
    chronology = report["chronology"]
    assert chronology["train_last_observation_day"] < chronology["validation_first_observation_day"]
    assert chronology["validation_last_observation_day"] < chronology["test_first_observation_day"]
    assert report["promotion_gate"]["owner_approved"] is True
    assert report["promotion_gate"]["passed"] is True
    assert report["promotion_gate"]["reasons"] == []
    assert any("synthetic" in item.lower() for item in report["limitations"])
    for horizon_key in ("7d", "14d", "30d"):
        horizon_report = report["horizons"][horizon_key]
        assert set(horizon_report) >= {
            "validation",
            "test",
            "baseline_historical",
            "baseline_coverage_rule",
            "baseline_historical_validation",
            "baseline_coverage_rule_validation",
        }
        test = horizon_report["test"]
        assert test["sample_count"] == 120
        assert test["brier_score"] < horizon_report["baseline_historical"]["brier_score"]
        assert test["brier_score"] < horizon_report["baseline_coverage_rule"]["brier_score"]
        assert test["recall"] >= 0.70
        assert test["false_alert_rate"] <= 0.25
        bucket_samples = sum(item["sample_count"] for item in test["calibration"])
        assert bucket_samples == test["sample_count"]
        assert [item["bucket"] for item in test["calibration"]] == [
            "0.0-0.2",
            "0.2-0.4",
            "0.4-0.6",
            "0.6-0.8",
            "0.8-1.0",
        ]
        assert len(report["model_parameters"]["weights_by_horizon"][horizon_key]) == len(
            feature_names()
        )


def test_evaluation_is_reproducible() -> None:
    first = run_stockout_evaluation(owner_approved=True)
    second = run_stockout_evaluation(owner_approved=True)
    assert first == second


def test_promotion_gate_requires_owner_approval() -> None:
    report = run_stockout_evaluation(owner_approved=True)
    unapproved = copy.deepcopy(report)
    decision = evaluate_promotion_gate(unapproved, owner_approved=False)
    assert decision.promoted is False
    assert decision.owner_approved is False
    assert "explicit_owner_approval_required" in decision.reasons


def test_promotion_gate_rejects_weak_metrics_and_threshold_failures() -> None:
    base = run_stockout_evaluation(owner_approved=True)
    weak = copy.deepcopy(base)
    for horizon_key in ("7d", "14d", "30d"):
        horizon = weak["horizons"][horizon_key]
        horizon["test"]["recall"] = 0.10
        horizon["test"]["false_alert_rate"] = 0.90
        horizon["test"]["brier_score"] = 0.95
        horizon["test"]["sample_count"] = 5
        horizon["validation"]["brier_score"] = 0.10
    decision = evaluate_promotion_gate(weak, owner_approved=True)
    assert decision.promoted is False
    joined = ",".join(decision.reasons)
    for expected in (
        "insufficient_test_samples",
        "not_better_than_historical_baseline_brier",
        "not_better_than_coverage_rule_brier",
        "recall_below_threshold",
        "false_alert_rate_above_threshold",
    ):
        assert expected in joined

    drift = copy.deepcopy(base)
    drift["horizons"]["7d"]["validation"]["brier_score"] = 0.01
    drift["horizons"]["7d"]["test"]["brier_score"] = 0.20
    # Keep candidate better than both baselines so only the drift check fails.
    drift["horizons"]["7d"]["baseline_historical"]["brier_score"] = 0.30
    drift["horizons"]["7d"]["baseline_coverage_rule"]["brier_score"] = 0.30
    drift_decision = evaluate_promotion_gate(drift, owner_approved=True)
    assert drift_decision.promoted is False
    assert any("brier_drift_above_threshold" in reason for reason in drift_decision.reasons)

    config = PromotionGateConfig(min_recall=0.99, max_false_alert_rate=0.01)
    strict = evaluate_promotion_gate(base, owner_approved=True, config=config)
    assert strict.promoted is False
    assert strict.reasons


def test_promotion_gate_rejects_missing_report_sections() -> None:
    decision = evaluate_promotion_gate({}, owner_approved=True)
    assert decision.promoted is False
    assert "missing_horizon_evaluation" in decision.reasons

    incomplete = copy.deepcopy(run_stockout_evaluation(owner_approved=True))
    incomplete["horizons"]["14d"].pop("baseline_coverage_rule")
    incomplete["horizons"].pop("30d")
    incomplete_decision = evaluate_promotion_gate(incomplete, owner_approved=True)
    assert incomplete_decision.promoted is False
    assert "14d:incomplete_metrics" in incomplete_decision.reasons
    assert "30d:missing_evaluation" in incomplete_decision.reasons


def test_synthetic_positive_rates_are_nested_and_chronology_metadata_is_filled() -> None:
    samples = generate_synthetic_stockout_samples(120)
    assert isinstance(samples[0], StockoutSample)
    report = eval_module.run_stockout_evaluation(owner_approved=False)
    assert report["validation_scope"] == "synthetic_validation_only"
    assert report["promotion_gate"]["passed"] is False
    assert "explicit_owner_approval_required" in report["promotion_gate"]["reasons"]
    assert report["chronology"]["test_first_observation_day"] > 0
