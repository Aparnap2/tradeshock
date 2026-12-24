"""Pure Phase 5 deterministic impact and scenario calculation engine.

All monetary and quantity arithmetic uses ``Decimal``. LLMs MUST NEVER perform
authoritative calculations.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

FORMULA_VERSION = "impact_v1.0.0"


@dataclass(frozen=True, slots=True)
class SkuExposureInput:
    sku_code: str
    available_inventory: Decimal | None
    avg_daily_demand: Decimal | None
    unit_cost: Decimal | None
    selling_price: Decimal | None
    currency: str | None
    affected_po_qty: Decimal | None
    affected_po_value: Decimal | None
    disruption_days: int
    expedite_premium_rate: Decimal = Decimal("0.20")
    alt_sourcing_premium_rate: Decimal = Decimal("0.15")


@dataclass(frozen=True, slots=True)
class SkuImpactResult:
    sku_code: str
    currency: str | None
    coverage_days: Decimal | None
    potential_shortage_units: Decimal | None
    stockout_days: Decimal | None
    po_value_at_risk: Decimal | None
    revenue_at_risk: Decimal | None
    gross_margin_at_risk: Decimal | None
    expediting_cost_estimate: Decimal | None
    incremental_sourcing_cost: Decimal | None
    total_estimated_disruption_cost: Decimal | None
    missing_inputs: tuple[str, ...]
    formula_version: str = FORMULA_VERSION


@dataclass(frozen=True, slots=True)
class ScenarioComparison:
    scenario_name: str
    disruption_days: int
    total_po_exposure: Decimal | None
    total_revenue_at_risk: Decimal | None
    total_disruption_cost: Decimal | None
    stockout_skus: int
    formula_version: str = FORMULA_VERSION


def calculate_sku_impact(item: SkuExposureInput) -> SkuImpactResult:
    """Calculate deterministic operational and financial exposure for a single SKU."""
    missing: list[str] = []
    if item.available_inventory is None:
        missing.append("available_inventory")
    if item.avg_daily_demand is None or item.avg_daily_demand <= 0:
        missing.append("avg_daily_demand")
    if item.unit_cost is None:
        missing.append("unit_cost")
    if item.currency is None:
        missing.append("currency")
    if item.selling_price is None:
        missing.append("selling_price")

    coverage_days: Decimal | None = None
    shortage_units: Decimal | None = None
    stockout_days: Decimal | None = None
    if item.available_inventory is not None and item.avg_daily_demand and item.avg_daily_demand > 0:
        coverage_days = (item.available_inventory / item.avg_daily_demand).quantize(Decimal("0.01"))
        demand_during = item.avg_daily_demand * Decimal(item.disruption_days)
        shortage_units = max(Decimal("0.00"), demand_during - item.available_inventory).quantize(
            Decimal("0.01")
        )
        stockout_days = max(
            Decimal("0.00"), Decimal(item.disruption_days) - coverage_days
        ).quantize(Decimal("0.01"))

    po_value = (
        item.affected_po_value.quantize(Decimal("0.01"))
        if item.affected_po_value is not None
        else None
    )

    revenue_at_risk: Decimal | None = None
    margin_at_risk: Decimal | None = None
    if shortage_units is not None and item.selling_price is not None:
        revenue_at_risk = (shortage_units * item.selling_price).quantize(Decimal("0.01"))
        if item.unit_cost is not None:
            unit_margin = max(Decimal("0"), item.selling_price - item.unit_cost)
            margin_at_risk = (shortage_units * unit_margin).quantize(Decimal("0.01"))

    expedite_cost: Decimal | None = None
    alt_cost: Decimal | None = None
    total_cost: Decimal | None = None
    if shortage_units is not None and item.unit_cost is not None:
        shortage_cost = shortage_units * item.unit_cost
        expedite_cost = (shortage_cost * item.expedite_premium_rate).quantize(Decimal("0.01"))
        alt_cost = (shortage_cost * item.alt_sourcing_premium_rate).quantize(Decimal("0.01"))
        margin_component = margin_at_risk if margin_at_risk is not None else Decimal("0.00")
        total_cost = (margin_component + expedite_cost + alt_cost).quantize(Decimal("0.01"))

    return SkuImpactResult(
        sku_code=item.sku_code,
        currency=item.currency,
        coverage_days=coverage_days,
        potential_shortage_units=shortage_units,
        stockout_days=stockout_days,
        po_value_at_risk=po_value,
        revenue_at_risk=revenue_at_risk,
        gross_margin_at_risk=margin_at_risk,
        expediting_cost_estimate=expedite_cost,
        incremental_sourcing_cost=alt_cost,
        total_estimated_disruption_cost=total_cost,
        missing_inputs=tuple(missing),
    )


def compare_scenarios(
    items: list[SkuExposureInput],
    *,
    best_days: int = 10,
    base_days: int = 30,
    worst_days: int = 60,
) -> list[ScenarioComparison]:
    """Run deterministic best / base / worst disruption-duration scenarios."""
    results: list[ScenarioComparison] = []
    for name, days in (("best", best_days), ("base", base_days), ("worst", worst_days)):
        sku_res = [
            calculate_sku_impact(
                SkuExposureInput(
                    sku_code=i.sku_code,
                    available_inventory=i.available_inventory,
                    avg_daily_demand=i.avg_daily_demand,
                    unit_cost=i.unit_cost,
                    selling_price=i.selling_price,
                    currency=i.currency,
                    affected_po_qty=i.affected_po_qty,
                    affected_po_value=i.affected_po_value,
                    disruption_days=days,
                    expedite_premium_rate=i.expedite_premium_rate,
                    alt_sourcing_premium_rate=i.alt_sourcing_premium_rate,
                )
            )
            for i in items
        ]
        po_vals = [r.po_value_at_risk for r in sku_res if r.po_value_at_risk is not None]
        rev_vals = [r.revenue_at_risk for r in sku_res if r.revenue_at_risk is not None]
        cost_vals = [
            r.total_estimated_disruption_cost
            for r in sku_res
            if r.total_estimated_disruption_cost is not None
        ]
        stockouts = sum(1 for r in sku_res if r.stockout_days is not None and r.stockout_days > 0)
        results.append(
            ScenarioComparison(
                scenario_name=name,
                disruption_days=days,
                total_po_exposure=sum(po_vals, Decimal("0.00")) if po_vals else None,
                total_revenue_at_risk=sum(rev_vals, Decimal("0.00")) if rev_vals else None,
                total_disruption_cost=sum(cost_vals, Decimal("0.00")) if cost_vals else None,
                stockout_skus=stockouts,
            )
        )
    return results
