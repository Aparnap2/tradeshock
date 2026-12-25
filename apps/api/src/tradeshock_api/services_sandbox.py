"""Persistence and serialization for deterministic procurement sandbox runs."""

from __future__ import annotations

from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from tradeshock_contracts.lifecycle import SandboxScenarioCreateRequest, SandboxSkuSnapshot
from tradeshock_database.lifecycle_models import InvestigationModel, ScenarioRunModel
from tradeshock_domain.errors import NotFoundError
from tradeshock_domain.sandbox import (
    SANDBOX_FORMULA_VERSION,
    SandboxResult,
    SandboxScenarioInput,
    SandboxSkuInput,
    build_seeded_sandbox_skus,
    run_procurement_sandbox,
)


def _decimal_str(value: Decimal | None) -> str | None:
    return str(value) if value is not None else None


def _sku_input_from_contract(snapshot: SandboxSkuSnapshot) -> SandboxSkuInput:
    return SandboxSkuInput(
        sku_code=snapshot.sku_code,
        available_inventory=snapshot.available_inventory,
        avg_daily_demand=snapshot.avg_daily_demand,
        open_po_qty=snapshot.open_po_qty,
        unit_cost=snapshot.unit_cost,
        selling_price=snapshot.selling_price,
        currency=snapshot.currency,
    )


def sku_input_snapshot(sku: SandboxSkuInput) -> dict[str, Any]:
    return {
        "sku_code": sku.sku_code,
        "available_inventory": _decimal_str(sku.available_inventory),
        "avg_daily_demand": _decimal_str(sku.avg_daily_demand),
        "open_po_qty": _decimal_str(sku.open_po_qty),
        "unit_cost": _decimal_str(sku.unit_cost),
        "selling_price": _decimal_str(sku.selling_price),
        "currency": sku.currency,
    }


def build_sandbox_scenario(
    body: SandboxScenarioCreateRequest,
) -> tuple[SandboxScenarioInput, dict[str, Any]]:
    if body.sku_inputs:
        skus = tuple(_sku_input_from_contract(item) for item in body.sku_inputs)
        environment_source = "custom"
    else:
        skus = build_seeded_sandbox_skus(seed=body.seed)
        environment_source = "seeded"
    scenario = SandboxScenarioInput(
        delay_days=body.delay_days,
        demand_multiplier=body.demand_multiplier,
        alternative_supplier_lead_time_days=body.alternative_supplier_lead_time_days,
        alternative_supplier_qualified=body.alternative_supplier_qualified,
        emergency_procurement_premium_rate=body.emergency_procurement_premium_rate,
        alternative_supplier_premium_rate=body.alternative_supplier_premium_rate,
        partial_fulfilment_ratio=body.partial_fulfilment_ratio,
        injected_failure_mode=body.injected_failure_mode,
        sku_inputs=skus,
    )
    inputs_snapshot: dict[str, Any] = {
        "mode": "procurement_sandbox",
        "name": body.name,
        "investigation_id": str(body.investigation_id) if body.investigation_id else None,
        "delay_days": body.delay_days,
        "demand_multiplier": str(body.demand_multiplier),
        "alternative_supplier_lead_time_days": body.alternative_supplier_lead_time_days,
        "alternative_supplier_qualified": body.alternative_supplier_qualified,
        "emergency_procurement_premium_rate": str(body.emergency_procurement_premium_rate),
        "alternative_supplier_premium_rate": str(body.alternative_supplier_premium_rate),
        "partial_fulfilment_ratio": str(body.partial_fulfilment_ratio),
        "injected_failure_mode": body.injected_failure_mode,
        "seed": body.seed,
        "environment_source": environment_source,
        "sku_count": len(skus),
        "sku_inputs": [sku_input_snapshot(sku) for sku in skus],
        "formula_version": SANDBOX_FORMULA_VERSION,
    }
    return scenario, inputs_snapshot


def sandbox_result_snapshot(result: SandboxResult) -> dict[str, Any]:
    per_sku: list[dict[str, Any]] = []
    for row in result.per_sku:
        per_sku.append(
            {
                "sku_code": row.sku_code,
                "currency": row.currency,
                "effective_daily_demand": _decimal_str(row.effective_daily_demand),
                "incoming_units": _decimal_str(row.incoming_units),
                "supply_units": _decimal_str(row.supply_units),
                "coverage_days": _decimal_str(row.coverage_days),
                "stockout_days": _decimal_str(row.stockout_days),
                "unmet_units": _decimal_str(row.unmet_units),
                "lost_revenue": _decimal_str(row.lost_revenue),
                "lost_margin": _decimal_str(row.lost_margin),
                "emergency_procurement_units": _decimal_str(row.emergency_procurement_units),
                "emergency_procurement_premium_cost": _decimal_str(
                    row.emergency_procurement_premium_cost
                ),
                "emergency_procurement_cost": _decimal_str(row.emergency_procurement_cost),
                "alternative_supplier_applicable": row.alternative_supplier_applicable,
                "alternative_stockout_days": _decimal_str(row.alternative_stockout_days),
                "alternative_supplier_cost": _decimal_str(row.alternative_supplier_cost),
                "missing_inputs": list(row.missing_inputs),
                "formula_version": row.formula_version,
            }
        )
    aggregate = result.aggregate
    aggregate_snapshot: dict[str, Any] = {
        "total_stockout_days": _decimal_str(aggregate.total_stockout_days),
        "total_unmet_units": _decimal_str(aggregate.total_unmet_units),
        "stockout_sku_count": aggregate.stockout_sku_count,
        "currency_totals": {
            currency: {
                "currency": totals.currency,
                "sku_count": totals.sku_count,
                "total_lost_revenue": _decimal_str(totals.total_lost_revenue),
                "total_lost_margin": _decimal_str(totals.total_lost_margin),
                "total_emergency_procurement_premium_cost": _decimal_str(
                    totals.total_emergency_procurement_premium_cost
                ),
                "total_emergency_procurement_cost": _decimal_str(
                    totals.total_emergency_procurement_cost
                ),
                "total_alternative_supplier_cost": _decimal_str(
                    totals.total_alternative_supplier_cost
                ),
            }
            for currency, totals in aggregate.currency_totals.items()
        },
        "missing_inputs": list(aggregate.missing_inputs),
        "formula_version": aggregate.formula_version,
    }
    return {
        "formula_version": result.formula_version,
        "scenario_name": result.scenario_name,
        "delay_days": result.delay_days,
        "injected_failure_mode": result.injected_failure_mode,
        "per_sku": per_sku,
        "aggregate": aggregate_snapshot,
    }


async def create_sandbox_run(
    session: AsyncSession, tenant_id: UUID, body: SandboxScenarioCreateRequest
) -> ScenarioRunModel:
    if body.investigation_id is not None:
        inv = (
            await session.execute(
                select(InvestigationModel).where(
                    InvestigationModel.id == body.investigation_id,
                    InvestigationModel.tenant_id == tenant_id,
                )
            )
        ).scalar_one_or_none()
        if inv is None:
            raise NotFoundError("Investigation not found.")
    scenario, inputs_snapshot = build_sandbox_scenario(body)
    result = run_procurement_sandbox(scenario, scenario_name=body.name)
    row = ScenarioRunModel(
        id=uuid4(),
        tenant_id=tenant_id,
        investigation_id=body.investigation_id,
        name=body.name,
        formula_version=SANDBOX_FORMULA_VERSION,
        inputs_snapshot=inputs_snapshot,
        outputs_snapshot=sandbox_result_snapshot(result),
        missing_inputs=list(result.aggregate.missing_inputs),
    )
    session.add(row)
    await session.flush()
    return row


async def list_sandbox_runs(session: AsyncSession, tenant_id: UUID) -> list[ScenarioRunModel]:
    rows = (
        (
            await session.execute(
                select(ScenarioRunModel)
                .where(
                    ScenarioRunModel.tenant_id == tenant_id,
                    ScenarioRunModel.formula_version == SANDBOX_FORMULA_VERSION,
                )
                .order_by(ScenarioRunModel.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return list(rows)


async def reset_sandbox(
    session: AsyncSession, tenant_id: UUID, *, seed: int, clear_runs: bool
) -> tuple[int, tuple[SandboxSkuInput, ...]]:
    existing = await list_sandbox_runs(session, tenant_id)
    cleared = len(existing) if clear_runs else 0
    if clear_runs and existing:
        await session.execute(
            delete(ScenarioRunModel).where(
                ScenarioRunModel.tenant_id == tenant_id,
                ScenarioRunModel.formula_version == SANDBOX_FORMULA_VERSION,
            )
        )
    return cleared, build_seeded_sandbox_skus(seed=seed)
