"""Deterministic stockout rule fallback engine tests."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

from ml.stockout import (
    HORIZONS,
    RULE_MODEL_NAME,
    RULE_VALIDATION_SCOPE,
    StockoutInput,
    risk_category,
    rule_based_prediction,
)

REFERENCE_DATE = date(2026, 12, 25)


def _base(**overrides: object) -> StockoutInput:
    values: dict[str, object] = {
        "available_qty": 20.0,
        "avg_daily_demand": 10.0,
        "open_po_qty": 0.0,
        "next_po_expected_date": None,
        "safety_stock_days": 7.0,
        "reorder_point": 40.0,
        "supplier_lead_time_days": 20.0,
        "supplier_on_time_rate": 0.9,
        "supplier_delay_count": 1,
        "supplier_shipment_count": 10,
        "supplier_concentration": 0.8,
        "active_disruption": True,
        "disruption_severity": "high",
        "supplier_substitutable": False,
    }
    values.update(overrides)
    return StockoutInput(**values)  # type: ignore[arg-type]


def test_fallback_is_deterministic_and_labelled() -> None:
    first = rule_based_prediction(_base(), reference_date=REFERENCE_DATE)
    second = rule_based_prediction(_base(), reference_date=REFERENCE_DATE)
    assert first == second
    assert first.model_name == RULE_MODEL_NAME
    assert first.prediction_mode == "rule_based_fallback"
    assert first.validation_scope == RULE_VALIDATION_SCOPE
    assert tuple(h.horizon_days for h in first.horizons) == HORIZONS
    assert all(0.0 <= h.probability <= 1.0 for h in first.horizons)
    assert first.limitations


def test_probabilities_are_monotonic_across_horizons() -> None:
    for snapshot in (
        _base(),
        _base(available_qty=100.0, active_disruption=False, disruption_severity="none"),
        _base(available_qty=0.0, open_po_qty=5.0, next_po_expected_date=date(2027, 1, 5)),
    ):
        result = rule_based_prediction(snapshot, reference_date=REFERENCE_DATE)
        probs = [h.probability for h in result.horizons]
        assert probs == sorted(probs)
        assert all(h.risk_category == risk_category(h.probability) for h in result.horizons)


def test_scarce_coverage_with_disruption_scores_higher_than_ample_safe_stock() -> None:
    low = rule_based_prediction(
        _base(
            available_qty=200.0,
            avg_daily_demand=5.0,
            safety_stock_days=10.0,
            supplier_delay_count=0,
            supplier_shipment_count=20,
            active_disruption=False,
            disruption_severity="none",
            supplier_substitutable=True,
        ),
        reference_date=REFERENCE_DATE,
    )
    high = rule_based_prediction(_base(), reference_date=REFERENCE_DATE)
    assert high.horizons[-1].probability > low.horizons[-1].probability
    assert low.horizons[-1].probability < 0.35
    assert high.horizons[-1].probability >= 0.35


def test_incoming_po_within_horizon_reduces_risk_only_after_arrival() -> None:
    no_po = rule_based_prediction(
        _base(available_qty=30.0, open_po_qty=0.0, active_disruption=True),
        reference_date=REFERENCE_DATE,
    )
    po_arrives_day_10 = rule_based_prediction(
        _base(
            available_qty=30.0,
            avg_daily_demand=10.0,
            open_po_qty=100.0,
            next_po_expected_date=date(2027, 1, 4),
            active_disruption=True,
        ),
        reference_date=REFERENCE_DATE,
    )
    day7_no = no_po.horizons[0].probability
    day7_po = po_arrives_day_10.horizons[0].probability
    day30_no = no_po.horizons[2].probability
    day30_po = po_arrives_day_10.horizons[2].probability
    assert day7_po == day7_no  # PO not yet arrived within day 7
    assert day30_po < day30_no  # PO expected within day 30 lowers risk


def test_missing_core_inputs_are_reported_not_silently_defaulted() -> None:
    snapshot = replace(
        _base(),
        available_qty=None,
        avg_daily_demand=None,
        open_po_qty=None,
        supplier_substitutable=None,
    )
    result = rule_based_prediction(snapshot, reference_date=REFERENCE_DATE)
    assert {
        "available_qty",
        "avg_daily_demand",
        "open_po_qty",
        "supplier_substitutable",
    }.issubset(result.missing_inputs)
    assert result.confidence == "low"
    assert result.data_quality_score < 0.85
    assert any("Missing inputs" in item for item in result.limitations)


def test_missing_delivery_date_is_explicitly_reported_when_po_is_open() -> None:
    result = rule_based_prediction(
        _base(open_po_qty=50.0, next_po_expected_date=None),
        reference_date=REFERENCE_DATE,
    )
    assert "next_po_expected_date" in result.missing_inputs
    # Open PO with unknown date cannot be assumed to arrive within any horizon.
    later = rule_based_prediction(
        _base(open_po_qty=50.0, next_po_expected_date=date(2026, 12, 27)),
        reference_date=REFERENCE_DATE,
    )
    assert result.horizons[-1].probability >= later.horizons[-1].probability


def test_contributions_explain_key_drivers_for_each_horizon() -> None:
    result = rule_based_prediction(_base(), reference_date=REFERENCE_DATE)
    for horizon in result.horizons:
        names = {c.feature for c in horizon.contributions}
        assert {
            "coverage_gap",
            "safety_stock_buffer",
            "reorder_point",
            "supplier_on_time",
            "supplier_delay_rate",
            "disruption",
        }.issubset(names)
        disruption = next(c for c in horizon.contributions if c.feature == "disruption")
        assert disruption.contribution > 0
    disruption_off = rule_based_prediction(
        _base(active_disruption=False, disruption_severity="none"),
        reference_date=REFERENCE_DATE,
    )
    assert result.horizons[0].probability > disruption_off.horizons[0].probability
