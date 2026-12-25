"""Deterministic procurement sandbox engine tests."""

from __future__ import annotations

from dataclasses import FrozenInstanceError
from decimal import Decimal

import pytest

from tradeshock_domain.sandbox import (
    DELAY_PRESETS,
    FAILURE_ALTERNATIVE_UNAVAILABLE,
    FAILURE_EMERGENCY_UNAVAILABLE,
    SANDBOX_FORMULA_VERSION,
    SandboxScenarioInput,
    SandboxSkuInput,
    build_seeded_sandbox_scenario,
    build_seeded_sandbox_skus,
    run_procurement_sandbox,
    run_procurement_sandbox_delay_presets,
)


def _sku(**overrides: object) -> SandboxSkuInput:
    values: dict[str, object] = {
        "sku_code": "SKU-TEST-001",
        "available_inventory": Decimal("180"),
        "avg_daily_demand": Decimal("12"),
        "open_po_qty": Decimal("500"),
        "unit_cost": Decimal("185"),
        "selling_price": Decimal("268.25"),
        "currency": "USD",
    }
    values.update(overrides)
    return SandboxSkuInput(**values)  # type: ignore[arg-type]


def test_sandbox_matches_manual_fixture() -> None:
    scenario = SandboxScenarioInput(
        delay_days=30,
        demand_multiplier=Decimal("1.25"),
        alternative_supplier_lead_time_days=10,
        alternative_supplier_qualified=True,
        emergency_procurement_premium_rate=Decimal("0.20"),
        alternative_supplier_premium_rate=Decimal("0.05"),
        partial_fulfilment_ratio=Decimal("0.40"),
        sku_inputs=(_sku(),),
    )
    result = run_procurement_sandbox(scenario, scenario_name="manual-fixture")
    assert result.formula_version == SANDBOX_FORMULA_VERSION
    assert result.scenario_name == "manual-fixture"
    assert result.delay_days == 30
    assert len(result.per_sku) == 1
    row = result.per_sku[0]
    assert row.formula_version == SANDBOX_FORMULA_VERSION
    assert row.effective_daily_demand == Decimal("15.0000")
    assert row.incoming_units == Decimal("200.00")
    assert row.supply_units == Decimal("380.00")
    assert row.coverage_days == Decimal("25.33")
    assert row.stockout_days == Decimal("4.67")
    assert row.unmet_units == Decimal("70.00")
    assert row.lost_revenue == Decimal("18777.50")
    assert row.lost_margin == Decimal("5827.50")
    assert row.emergency_procurement_units == Decimal("70.00")
    assert row.emergency_procurement_premium_cost == Decimal("2590.00")
    assert row.emergency_procurement_cost == Decimal("15540.00")
    assert row.alternative_supplier_applicable is True
    assert row.alternative_stockout_days == Decimal("0.00")
    assert row.alternative_supplier_cost == Decimal("13597.50")
    assert row.missing_inputs == ()

    aggregate = result.aggregate
    assert aggregate.total_stockout_days == Decimal("4.67")
    assert aggregate.total_unmet_units == Decimal("70.00")
    assert aggregate.stockout_sku_count == 1
    assert aggregate.missing_inputs == ()
    assert set(aggregate.currency_totals) == {"USD"}
    usd = aggregate.currency_totals["USD"]
    assert usd.sku_count == 1
    assert usd.total_lost_revenue == Decimal("18777.50")
    assert usd.total_lost_margin == Decimal("5827.50")
    assert usd.total_emergency_procurement_premium_cost == Decimal("2590.00")
    assert usd.total_emergency_procurement_cost == Decimal("15540.00")
    assert usd.total_alternative_supplier_cost == Decimal("13597.50")


def test_partial_fulfilment_demand_and_alternative_lead_time_effects() -> None:
    base_sku = _sku(
        available_inventory=Decimal("100"),
        avg_daily_demand=Decimal("10"),
        open_po_qty=Decimal("0"),
        unit_cost=Decimal("50"),
        selling_price=Decimal("80"),
    )
    full = run_procurement_sandbox(
        SandboxScenarioInput(
            delay_days=30,
            partial_fulfilment_ratio=Decimal("1.0"),
            sku_inputs=(
                _sku(
                    available_inventory=Decimal("200"),
                    avg_daily_demand=Decimal("10"),
                    open_po_qty=Decimal("300"),
                    unit_cost=Decimal("50"),
                    selling_price=Decimal("80"),
                ),
            ),
        )
    )
    assert full.aggregate.total_stockout_days == Decimal("0.00")
    assert full.aggregate.total_unmet_units == Decimal("0.00")
    assert full.aggregate.stockout_sku_count == 0

    zero_partial = run_procurement_sandbox(
        SandboxScenarioInput(
            delay_days=30,
            partial_fulfilment_ratio=Decimal("0.0"),
            sku_inputs=(base_sku,),
        )
    )
    row = zero_partial.per_sku[0]
    assert row.coverage_days == Decimal("10.00")
    assert row.stockout_days == Decimal("20.00")
    assert row.unmet_units == Decimal("200.00")
    assert row.lost_revenue == Decimal("16000.00")
    assert row.lost_margin == Decimal("6000.00")
    assert row.emergency_procurement_premium_cost == Decimal("2000.00")
    assert row.emergency_procurement_cost == Decimal("12000.00")
    assert row.alternative_supplier_applicable is False
    assert row.alternative_stockout_days is None
    assert row.alternative_supplier_cost is None

    higher_demand = run_procurement_sandbox(
        SandboxScenarioInput(
            delay_days=30,
            demand_multiplier=Decimal("2.0"),
            partial_fulfilment_ratio=Decimal("0.0"),
            sku_inputs=(base_sku,),
        )
    )
    high_row = higher_demand.per_sku[0]
    assert high_row.coverage_days == Decimal("5.00")
    assert high_row.stockout_days == Decimal("25.00")
    assert high_row.unmet_units == Decimal("500.00")
    assert high_row.unmet_units > row.unmet_units
    assert high_row.stockout_days > row.stockout_days

    early_alt = run_procurement_sandbox(
        SandboxScenarioInput(
            delay_days=30,
            alternative_supplier_qualified=True,
            alternative_supplier_lead_time_days=5,
            alternative_supplier_premium_rate=Decimal("0.05"),
            partial_fulfilment_ratio=Decimal("0.0"),
            sku_inputs=(base_sku,),
        )
    )
    late_alt = run_procurement_sandbox(
        SandboxScenarioInput(
            delay_days=30,
            alternative_supplier_qualified=True,
            alternative_supplier_lead_time_days=15,
            alternative_supplier_premium_rate=Decimal("0.05"),
            partial_fulfilment_ratio=Decimal("0.0"),
            sku_inputs=(base_sku,),
        )
    )
    too_late_alt = run_procurement_sandbox(
        SandboxScenarioInput(
            delay_days=30,
            alternative_supplier_qualified=True,
            alternative_supplier_lead_time_days=45,
            partial_fulfilment_ratio=Decimal("0.0"),
            sku_inputs=(base_sku,),
        )
    )
    early_row = early_alt.per_sku[0]
    late_row = late_alt.per_sku[0]
    too_late_row = too_late_alt.per_sku[0]
    assert early_row.alternative_supplier_applicable is True
    assert early_row.alternative_stockout_days == Decimal("0.00")
    assert early_row.alternative_supplier_cost == Decimal("10500.00")
    assert late_row.alternative_stockout_days == Decimal("5.00")
    assert too_late_row.alternative_supplier_applicable is False
    assert too_late_row.alternative_stockout_days is None
    assert too_late_row.alternative_supplier_cost is None
    # Baseline stockout is unchanged by alternative lead-time counterfactuals.
    assert early_row.stockout_days == late_row.stockout_days == row.stockout_days


def test_missing_inputs_are_explicit_and_never_defaulted() -> None:
    scenario = SandboxScenarioInput(
        delay_days=14,
        alternative_supplier_qualified=True,
        alternative_supplier_lead_time_days=None,
        sku_inputs=(
            SandboxSkuInput(
                sku_code="SKU-MISSING",
                available_inventory=None,
                avg_daily_demand=None,
                open_po_qty=None,
                unit_cost=None,
                selling_price=None,
                currency=None,
            ),
        ),
    )
    result = run_procurement_sandbox(scenario)
    row = result.per_sku[0]
    assert row.effective_daily_demand is None
    assert row.incoming_units is None
    assert row.supply_units is None
    assert row.coverage_days is None
    assert row.stockout_days is None
    assert row.unmet_units is None
    assert row.lost_revenue is None
    assert row.lost_margin is None
    assert row.emergency_procurement_cost is None
    assert row.alternative_stockout_days is None
    assert row.alternative_supplier_cost is None
    assert set(row.missing_inputs) == {
        "available_inventory",
        "avg_daily_demand",
        "open_po_qty",
        "unit_cost",
        "selling_price",
        "currency",
    }
    assert result.aggregate.total_stockout_days is None
    assert result.aggregate.total_unmet_units is None
    assert result.aggregate.stockout_sku_count == 0
    assert result.aggregate.currency_totals == {}
    assert set(result.aggregate.missing_inputs) == {
        "available_inventory",
        "avg_daily_demand",
        "open_po_qty",
        "unit_cost",
        "selling_price",
        "currency",
        "alternative_supplier_lead_time_days",
    }

    empty = run_procurement_sandbox(SandboxScenarioInput(delay_days=7, sku_inputs=()))
    assert empty.aggregate.missing_inputs == ("sku_inputs",)
    assert empty.aggregate.total_stockout_days == Decimal("0.00")


def test_seeded_environment_is_reproducible_and_delay_presets_are_monotonic() -> None:
    first_skus = build_seeded_sandbox_skus(seed=20261225, sku_count=3)
    second_skus = build_seeded_sandbox_skus(seed=20261225, sku_count=3)
    assert first_skus == second_skus
    assert build_seeded_sandbox_skus(seed=7, sku_count=3) != first_skus
    assert len(first_skus) == 3

    scenario = build_seeded_sandbox_scenario(seed=20261225, delay_days=7)
    presets = run_procurement_sandbox_delay_presets(scenario)
    assert len(presets) == len(DELAY_PRESETS) == 3
    assert [r.delay_days for r in presets] == [7, 14, 30]
    assert all(r.formula_version == SANDBOX_FORMULA_VERSION for r in presets)
    assert all(len(r.per_sku) == 3 for r in presets)
    assert run_procurement_sandbox_delay_presets(scenario) == presets

    stockout_days = [r.aggregate.total_stockout_days for r in presets]
    unmet_units = [r.aggregate.total_unmet_units for r in presets]
    assert all(value is not None for value in stockout_days)
    assert all(value is not None for value in unmet_units)
    numeric_stockout = [value for value in stockout_days if value is not None]
    numeric_unmet = [value for value in unmet_units if value is not None]
    assert numeric_stockout[0] == Decimal("0.00")
    assert numeric_stockout[0] < numeric_stockout[1] < numeric_stockout[2]
    assert numeric_unmet[0] <= numeric_unmet[1] <= numeric_unmet[2]
    assert numeric_unmet[0] < numeric_unmet[2]
    counts = [r.aggregate.stockout_sku_count for r in presets]
    assert counts == sorted(counts)
    assert counts[2] == 3


def test_injected_failure_modes_and_validation() -> None:
    sku = _sku(
        available_inventory=Decimal("100"),
        avg_daily_demand=Decimal("10"),
        open_po_qty=Decimal("0"),
        unit_cost=Decimal("50"),
        selling_price=Decimal("80"),
    )
    baseline = run_procurement_sandbox(
        SandboxScenarioInput(
            delay_days=30,
            alternative_supplier_qualified=True,
            alternative_supplier_lead_time_days=5,
            partial_fulfilment_ratio=Decimal("0"),
            sku_inputs=(sku,),
        )
    )
    alt_down = run_procurement_sandbox(
        SandboxScenarioInput(
            delay_days=30,
            alternative_supplier_qualified=True,
            alternative_supplier_lead_time_days=5,
            partial_fulfilment_ratio=Decimal("0"),
            injected_failure_mode=FAILURE_ALTERNATIVE_UNAVAILABLE,
            sku_inputs=(sku,),
        )
    )
    assert alt_down.injected_failure_mode == FAILURE_ALTERNATIVE_UNAVAILABLE
    assert alt_down.per_sku[0].alternative_supplier_applicable is False
    assert alt_down.per_sku[0].alternative_supplier_cost is None
    assert alt_down.per_sku[0].stockout_days == baseline.per_sku[0].stockout_days
    assert (
        alt_down.per_sku[0].emergency_procurement_cost
        == baseline.per_sku[0].emergency_procurement_cost
    )

    emergency_down = run_procurement_sandbox(
        SandboxScenarioInput(
            delay_days=30,
            alternative_supplier_qualified=True,
            alternative_supplier_lead_time_days=5,
            partial_fulfilment_ratio=Decimal("0"),
            injected_failure_mode=FAILURE_EMERGENCY_UNAVAILABLE,
            sku_inputs=(sku,),
        )
    )
    emergency_row = emergency_down.per_sku[0]
    assert emergency_row.emergency_procurement_cost is None
    assert emergency_row.emergency_procurement_premium_cost is None
    assert emergency_row.unmet_units == Decimal("200.00")
    assert emergency_row.alternative_supplier_applicable is True

    with pytest.raises(ValueError):
        run_procurement_sandbox(SandboxScenarioInput(delay_days=0, sku_inputs=(sku,)))
    with pytest.raises(ValueError):
        run_procurement_sandbox(
            SandboxScenarioInput(delay_days=14, demand_multiplier=Decimal("0"), sku_inputs=(sku,))
        )
    with pytest.raises(ValueError):
        run_procurement_sandbox(
            SandboxScenarioInput(
                delay_days=14, partial_fulfilment_ratio=Decimal("1.01"), sku_inputs=(sku,)
            )
        )
    with pytest.raises(ValueError):
        run_procurement_sandbox(
            SandboxScenarioInput(
                delay_days=14,
                emergency_procurement_premium_rate=Decimal("-0.10"),
                sku_inputs=(sku,),
            )
        )
    with pytest.raises(ValueError):
        run_procurement_sandbox(
            SandboxScenarioInput(
                delay_days=14,
                alternative_supplier_qualified=True,
                alternative_supplier_lead_time_days=-1,
                sku_inputs=(sku,),
            )
        )
    with pytest.raises(ValueError):
        run_procurement_sandbox(
            SandboxScenarioInput(delay_days=14, injected_failure_mode="mystery", sku_inputs=(sku,))
        )
    with pytest.raises(ValueError):
        build_seeded_sandbox_skus(sku_count=0)


def test_currencies_are_aggregated_separately_and_results_are_immutable() -> None:
    usd = _sku(sku_code="SKU-USD", currency="USD")
    eur = _sku(sku_code="SKU-EUR", currency="EUR")
    scenario = SandboxScenarioInput(
        delay_days=30,
        demand_multiplier=Decimal("1.25"),
        partial_fulfilment_ratio=Decimal("0.4"),
        sku_inputs=(usd, eur),
    )
    result = run_procurement_sandbox(scenario)
    assert set(result.aggregate.currency_totals) == {"USD", "EUR"}
    assert result.aggregate.currency_totals["USD"].total_lost_revenue == Decimal("18777.50")
    assert result.aggregate.currency_totals["EUR"].total_lost_revenue == Decimal("18777.50")
    assert result.aggregate.total_unmet_units == Decimal("140.00")
    assert result.aggregate.stockout_sku_count == 2

    with pytest.raises(FrozenInstanceError):
        result.delay_days = 7  # type: ignore[misc]
    with pytest.raises(FrozenInstanceError):
        scenario.sku_inputs = ()  # type: ignore[misc]
