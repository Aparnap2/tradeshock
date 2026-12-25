"""Deterministic procurement scenario sandbox engine.

All calculations use ``Decimal`` and are pure functions of an immutable
scenario snapshot. The engine never mutates live suppliers, purchase orders,
inventory, or commitments; persistence is handled by the API layer.

Formula assumptions (``procurement_sandbox_v1.0.0``):
- ``delay_days`` is the disruption horizon.
- Effective daily demand is ``avg_daily_demand * demand_multiplier``.
- Available supply is ``available_inventory + open_po_qty * partial_fulfilment_ratio``.
- ``unmet_units`` are demand during the delay that exceeds available supply.
- ``stockout_days`` is the portion of the delay after supply coverage ends.
- Emergency procurement covers all unmet units immediately at ``unit_cost``
  plus ``emergency_procurement_premium_rate``.
- Alternative sourcing is applicable only when the supplier is qualified and
  its lead time falls within the delay horizon. It covers unmet units at
  ``unit_cost`` plus ``alternative_supplier_premium_rate`` and leaves stockout
  days from coverage end until its delivery arrives.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from decimal import Decimal

SANDBOX_FORMULA_VERSION = "procurement_sandbox_v1.0.0"
DELAY_PRESETS: tuple[int, ...] = (7, 14, 30)
FAILURE_ALTERNATIVE_UNAVAILABLE = "alternative_supplier_unavailable"
FAILURE_EMERGENCY_UNAVAILABLE = "emergency_procurement_unavailable"
SUPPORTED_FAILURE_MODES: tuple[str, ...] = (
    FAILURE_ALTERNATIVE_UNAVAILABLE,
    FAILURE_EMERGENCY_UNAVAILABLE,
)

_ZERO = Decimal("0.00")
_CENT = Decimal("0.01")
_MASK_64 = (1 << 64) - 1


@dataclass(frozen=True, slots=True)
class SandboxSkuInput:
    sku_code: str
    available_inventory: Decimal | None
    avg_daily_demand: Decimal | None
    open_po_qty: Decimal | None
    unit_cost: Decimal | None
    selling_price: Decimal | None
    currency: str | None


@dataclass(frozen=True, slots=True)
class SandboxScenarioInput:
    delay_days: int
    demand_multiplier: Decimal = Decimal("1.0")
    alternative_supplier_lead_time_days: int | None = None
    alternative_supplier_qualified: bool = False
    emergency_procurement_premium_rate: Decimal = Decimal("0.20")
    alternative_supplier_premium_rate: Decimal = Decimal("0.00")
    partial_fulfilment_ratio: Decimal = Decimal("1.0")
    injected_failure_mode: str | None = None
    sku_inputs: tuple[SandboxSkuInput, ...] = ()


@dataclass(frozen=True, slots=True)
class SandboxSkuResult:
    sku_code: str
    currency: str | None
    effective_daily_demand: Decimal | None
    incoming_units: Decimal | None
    supply_units: Decimal | None
    coverage_days: Decimal | None
    stockout_days: Decimal | None
    unmet_units: Decimal | None
    lost_revenue: Decimal | None
    lost_margin: Decimal | None
    emergency_procurement_units: Decimal | None
    emergency_procurement_premium_cost: Decimal | None
    emergency_procurement_cost: Decimal | None
    alternative_supplier_applicable: bool
    alternative_stockout_days: Decimal | None
    alternative_supplier_cost: Decimal | None
    missing_inputs: tuple[str, ...]
    formula_version: str = SANDBOX_FORMULA_VERSION


@dataclass(frozen=True, slots=True)
class SandboxCurrencyTotals:
    currency: str
    sku_count: int
    total_lost_revenue: Decimal | None
    total_lost_margin: Decimal | None
    total_emergency_procurement_premium_cost: Decimal | None
    total_emergency_procurement_cost: Decimal | None
    total_alternative_supplier_cost: Decimal | None


@dataclass(frozen=True, slots=True)
class SandboxAggregate:
    total_stockout_days: Decimal | None
    total_unmet_units: Decimal | None
    stockout_sku_count: int
    currency_totals: dict[str, SandboxCurrencyTotals]
    missing_inputs: tuple[str, ...]
    formula_version: str = SANDBOX_FORMULA_VERSION


@dataclass(frozen=True, slots=True)
class SandboxResult:
    scenario_name: str | None
    delay_days: int
    injected_failure_mode: str | None
    per_sku: tuple[SandboxSkuResult, ...]
    aggregate: SandboxAggregate
    formula_version: str = SANDBOX_FORMULA_VERSION


class _LCG:
    """Small deterministic PRNG so seeded fixtures stay stable across runtimes."""

    def __init__(self, seed: int) -> None:
        self.state = seed & _MASK_64

    def unit(self) -> float:
        self.state = (self.state * 6364136223846793005 + 1442695040888963407) & _MASK_64
        return self.state / float(1 << 64)


def build_seeded_sandbox_skus(
    *, seed: int = 20261225, sku_count: int = 3
) -> tuple[SandboxSkuInput, ...]:
    """Build a reproducible synthetic SKU environment from a seed."""
    if sku_count < 1:
        raise ValueError("sku_count must be at least 1")
    if sku_count > 50:
        raise ValueError("sku_count must be at most 50")
    rng = _LCG(seed)
    rows: list[SandboxSkuInput] = []
    for index in range(sku_count):
        if index == 0:
            demand = Decimal("12.00")
            coverage_target = Decimal("11.50")
            po_cover_days = Decimal("4.00")
            unit_cost = Decimal("185.00")
            selling_price = Decimal("268.25")
        else:
            demand = Decimal(str(round(8.0 + rng.unit() * 26.0, 2)))
            coverage_target = Decimal(str(round(8.0 + rng.unit() * 16.0, 2)))
            po_cover_days = Decimal(str(round(2.0 + rng.unit() * 4.0, 2)))
            unit_cost = Decimal(str(round(30.0 + rng.unit() * 220.0, 2)))
            selling_price = (unit_cost * Decimal("1.45")).quantize(_CENT)
        inventory = (demand * coverage_target).quantize(_CENT)
        open_po_qty = (demand * po_cover_days).quantize(_CENT)
        rows.append(
            SandboxSkuInput(
                sku_code=f"SKU-SBX-{index + 1:03d}",
                available_inventory=inventory,
                avg_daily_demand=demand,
                open_po_qty=open_po_qty,
                unit_cost=unit_cost,
                selling_price=selling_price,
                currency="USD",
            )
        )
    return tuple(rows)


def build_seeded_sandbox_scenario(
    *,
    seed: int = 20261225,
    delay_days: int = 14,
    demand_multiplier: Decimal = Decimal("1.0"),
    alternative_supplier_lead_time_days: int | None = None,
    alternative_supplier_qualified: bool = False,
    emergency_procurement_premium_rate: Decimal = Decimal("0.20"),
    alternative_supplier_premium_rate: Decimal = Decimal("0.05"),
    partial_fulfilment_ratio: Decimal = Decimal("0.25"),
    injected_failure_mode: str | None = None,
    sku_count: int = 3,
) -> SandboxScenarioInput:
    """Build a scenario backed by a reproducible seeded synthetic environment."""
    return SandboxScenarioInput(
        delay_days=delay_days,
        demand_multiplier=demand_multiplier,
        alternative_supplier_lead_time_days=alternative_supplier_lead_time_days,
        alternative_supplier_qualified=alternative_supplier_qualified,
        emergency_procurement_premium_rate=emergency_procurement_premium_rate,
        alternative_supplier_premium_rate=alternative_supplier_premium_rate,
        partial_fulfilment_ratio=partial_fulfilment_ratio,
        injected_failure_mode=injected_failure_mode,
        sku_inputs=build_seeded_sandbox_skus(seed=seed, sku_count=sku_count),
    )


def _normalize_failure_mode(value: str | None) -> str | None:
    if value is None or value == "" or value == "none":
        return None
    if value not in SUPPORTED_FAILURE_MODES:
        raise ValueError(f"Unsupported injected_failure_mode: {value}")
    return value


def _validate_scenario(scenario: SandboxScenarioInput) -> tuple[Decimal, str | None]:
    if scenario.delay_days <= 0 or scenario.delay_days > 365:
        raise ValueError("delay_days must be between 1 and 365")
    if scenario.demand_multiplier <= 0:
        raise ValueError("demand_multiplier must be positive")
    if scenario.partial_fulfilment_ratio < 0 or scenario.partial_fulfilment_ratio > 1:
        raise ValueError("partial_fulfilment_ratio must be between 0 and 1")
    if scenario.emergency_procurement_premium_rate < 0:
        raise ValueError("emergency_procurement_premium_rate must be non-negative")
    if scenario.alternative_supplier_premium_rate < 0:
        raise ValueError("alternative_supplier_premium_rate must be non-negative")
    if (
        scenario.alternative_supplier_lead_time_days is not None
        and scenario.alternative_supplier_lead_time_days < 0
    ):
        raise ValueError("alternative_supplier_lead_time_days must be non-negative")
    if scenario.alternative_supplier_lead_time_days is not None and (
        scenario.alternative_supplier_lead_time_days > 365
    ):
        raise ValueError("alternative_supplier_lead_time_days must be at most 365")
    failure_mode = _normalize_failure_mode(scenario.injected_failure_mode)
    return scenario.demand_multiplier, failure_mode


def _skus_missing_inputs(sku: SandboxSkuInput) -> tuple[str, ...]:
    missing: list[str] = []
    if sku.available_inventory is None:
        missing.append("available_inventory")
    elif sku.available_inventory < 0:
        raise ValueError(f"{sku.sku_code}: available_inventory must be non-negative")
    if sku.avg_daily_demand is None:
        missing.append("avg_daily_demand")
    elif sku.avg_daily_demand < 0:
        raise ValueError(f"{sku.sku_code}: avg_daily_demand must be non-negative")
    elif sku.avg_daily_demand == 0:
        missing.append("avg_daily_demand")
    if sku.open_po_qty is None:
        missing.append("open_po_qty")
    elif sku.open_po_qty < 0:
        raise ValueError(f"{sku.sku_code}: open_po_qty must be non-negative")
    if sku.unit_cost is None:
        missing.append("unit_cost")
    elif sku.unit_cost < 0:
        raise ValueError(f"{sku.sku_code}: unit_cost must be non-negative")
    if sku.selling_price is None:
        missing.append("selling_price")
    elif sku.selling_price < 0:
        raise ValueError(f"{sku.sku_code}: selling_price must be non-negative")
    if sku.currency is None or sku.currency.strip() == "":
        missing.append("currency")
    return tuple(missing)


def _calculate_sku(
    sku: SandboxSkuInput,
    scenario: SandboxScenarioInput,
    *,
    demand_multiplier: Decimal,
    failure_mode: str | None,
) -> SandboxSkuResult:
    missing = _skus_missing_inputs(sku)
    operational_ready = (
        sku.available_inventory is not None
        and sku.avg_daily_demand is not None
        and sku.avg_daily_demand > 0
        and sku.open_po_qty is not None
    )

    effective_daily_demand: Decimal | None = None
    incoming_units: Decimal | None = None
    supply_units: Decimal | None = None
    coverage_days: Decimal | None = None
    stockout_days: Decimal | None = None
    unmet_units: Decimal | None = None
    lost_revenue: Decimal | None = None
    lost_margin: Decimal | None = None
    emergency_units: Decimal | None = None
    emergency_premium_cost: Decimal | None = None
    emergency_cost: Decimal | None = None
    alternative_applicable = False
    alternative_stockout_days: Decimal | None = None
    alternative_cost: Decimal | None = None

    if operational_ready:
        assert sku.available_inventory is not None
        assert sku.avg_daily_demand is not None
        assert sku.open_po_qty is not None
        effective_daily_demand = (sku.avg_daily_demand * demand_multiplier).quantize(
            Decimal("0.0001")
        )
        incoming_units = (sku.open_po_qty * scenario.partial_fulfilment_ratio).quantize(_CENT)
        supply_units = (sku.available_inventory + incoming_units).quantize(_CENT)
        raw_coverage = supply_units / effective_daily_demand
        coverage_days = raw_coverage.quantize(_CENT)
        demand_during = effective_daily_demand * Decimal(scenario.delay_days)
        unmet_units = max(Decimal("0.00"), demand_during - supply_units).quantize(_CENT)
        stockout_days = max(Decimal("0.00"), Decimal(scenario.delay_days) - raw_coverage).quantize(
            _CENT
        )

        if sku.selling_price is not None:
            lost_revenue = (unmet_units * sku.selling_price).quantize(_CENT)
            if sku.unit_cost is not None:
                unit_margin = max(Decimal("0.00"), sku.selling_price - sku.unit_cost)
                lost_margin = (unmet_units * unit_margin).quantize(_CENT)

        if sku.unit_cost is not None and failure_mode != FAILURE_EMERGENCY_UNAVAILABLE:
            emergency_units = unmet_units
            emergency_premium_cost = (
                unmet_units * sku.unit_cost * scenario.emergency_procurement_premium_rate
            ).quantize(_CENT)
            emergency_cost = (
                unmet_units
                * sku.unit_cost
                * (Decimal("1") + scenario.emergency_procurement_premium_rate)
            ).quantize(_CENT)

        alt_qualified = (
            scenario.alternative_supplier_qualified
            and failure_mode != FAILURE_ALTERNATIVE_UNAVAILABLE
        )
        alt_lead = scenario.alternative_supplier_lead_time_days
        alternative_applicable = (
            alt_qualified and alt_lead is not None and alt_lead <= scenario.delay_days
        )
        if alternative_applicable:
            assert alt_lead is not None
            alternative_stockout_days = max(
                Decimal("0.00"), Decimal(alt_lead) - raw_coverage
            ).quantize(_CENT)
            if sku.unit_cost is not None:
                alternative_cost = (
                    unmet_units
                    * sku.unit_cost
                    * (Decimal("1") + scenario.alternative_supplier_premium_rate)
                ).quantize(_CENT)

    return SandboxSkuResult(
        sku_code=sku.sku_code,
        currency=sku.currency,
        effective_daily_demand=effective_daily_demand,
        incoming_units=incoming_units,
        supply_units=supply_units,
        coverage_days=coverage_days,
        stockout_days=stockout_days,
        unmet_units=unmet_units,
        lost_revenue=lost_revenue,
        lost_margin=lost_margin,
        emergency_procurement_units=emergency_units,
        emergency_procurement_premium_cost=emergency_premium_cost,
        emergency_procurement_cost=emergency_cost,
        alternative_supplier_applicable=alternative_applicable,
        alternative_stockout_days=alternative_stockout_days,
        alternative_supplier_cost=alternative_cost,
        missing_inputs=missing,
    )


def _sum_or_none(values: list[Decimal | None]) -> Decimal | None:
    if not values or any(value is None for value in values):
        return None
    return sum((value for value in values if value is not None), _ZERO).quantize(_CENT)


def _currency_totals(rows: list[SandboxSkuResult]) -> dict[str, SandboxCurrencyTotals]:
    grouped: dict[str, list[SandboxSkuResult]] = {}
    for row in rows:
        if row.currency is None or row.currency.strip() == "":
            continue
        grouped.setdefault(row.currency, []).append(row)
    totals: dict[str, SandboxCurrencyTotals] = {}
    for currency, group in sorted(grouped.items()):
        totals[currency] = SandboxCurrencyTotals(
            currency=currency,
            sku_count=len(group),
            total_lost_revenue=_sum_or_none([row.lost_revenue for row in group]),
            total_lost_margin=_sum_or_none([row.lost_margin for row in group]),
            total_emergency_procurement_premium_cost=_sum_or_none(
                [row.emergency_procurement_premium_cost for row in group]
            ),
            total_emergency_procurement_cost=_sum_or_none(
                [row.emergency_procurement_cost for row in group]
            ),
            total_alternative_supplier_cost=_sum_or_none(
                [row.alternative_supplier_cost for row in group]
            ),
        )
    return totals


def run_procurement_sandbox(
    scenario: SandboxScenarioInput, *, scenario_name: str | None = None
) -> SandboxResult:
    """Run a deterministic procurement sandbox scenario without mutating live data."""
    demand_multiplier, failure_mode = _validate_scenario(scenario)
    scenario_missing: list[str] = []
    if (
        scenario.alternative_supplier_qualified
        and scenario.alternative_supplier_lead_time_days is None
    ):
        scenario_missing.append("alternative_supplier_lead_time_days")

    rows: list[SandboxSkuResult] = []
    for sku in scenario.sku_inputs:
        result = _calculate_sku(
            sku,
            scenario,
            demand_multiplier=demand_multiplier,
            failure_mode=failure_mode,
        )
        rows.append(result)

    all_operational = all(row.unmet_units is not None for row in rows)
    total_unmet = (
        sum((row.unmet_units for row in rows if row.unmet_units is not None), _ZERO).quantize(_CENT)
        if all_operational and rows
        else (_ZERO if not rows else None)
    )
    total_stockout = (
        sum(
            (row.stockout_days for row in rows if row.stockout_days is not None),
            _ZERO,
        ).quantize(_CENT)
        if all_operational and rows
        else (_ZERO if not rows else None)
    )
    missing_fields = sorted(
        {
            *scenario_missing,
            *(field for row in rows for field in row.missing_inputs),
        }
    )
    if not rows:
        missing_fields = sorted({*missing_fields, "sku_inputs"})
    aggregate = SandboxAggregate(
        total_stockout_days=total_stockout,
        total_unmet_units=total_unmet,
        stockout_sku_count=sum(
            1 for row in rows if row.stockout_days is not None and row.stockout_days > 0
        ),
        currency_totals=_currency_totals(rows),
        missing_inputs=tuple(missing_fields),
    )
    return SandboxResult(
        scenario_name=scenario_name,
        delay_days=scenario.delay_days,
        injected_failure_mode=failure_mode,
        per_sku=tuple(rows),
        aggregate=aggregate,
    )


def run_procurement_sandbox_delay_presets(
    scenario: SandboxScenarioInput,
    *,
    delays: tuple[int, ...] = DELAY_PRESETS,
    scenario_name: str | None = None,
) -> tuple[SandboxResult, ...]:
    """Run the same seeded snapshot across 7/14/30-day delay presets."""
    return tuple(
        run_procurement_sandbox(
            replace(scenario, delay_days=delay_days),
            scenario_name=scenario_name,
        )
        for delay_days in delays
    )
