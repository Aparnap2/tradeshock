"""Tenant-scoped report data collection and safe CSV rendering."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from tradeshock_contracts.intelligence import ReportResponse
from tradeshock_database.lifecycle_models import (
    ActionRequestModel,
    EventModel,
    InvestigationModel,
    MonitoringAlertModel,
    MonitoringRuleModel,
    RecommendationModel,
    ScenarioRunModel,
)
from tradeshock_database.supply_chain_models import (
    PurchaseOrderModel,
    SkuModel,
    SupplierModel,
)
from tradeshock_database.supply_chain_read import load_effective_po_lines
from tradeshock_domain.errors import NotFoundError
from tradeshock_domain.reports import (
    get_report_definition,
    neutralize_csv_cell,
    render_csv,
)

_CSV_SAFE_COLUMNS = {
    "id",
    "event_id",
    "investigation_id",
    "rule_id",
    "supplier_id",
    "customer_id",
    "sku_id",
}


async def _report_events(session: AsyncSession, tenant_id: UUID) -> list[dict[str, Any]]:
    rows = (
        (
            await session.execute(
                select(EventModel)
                .where(EventModel.tenant_id == tenant_id)
                .order_by(EventModel.retrieved_at.desc())
                .limit(2000)
            )
        )
        .scalars()
        .all()
    )
    return [
        {
            "id": r.id,
            "title": r.title,
            "category": r.category,
            "severity": r.severity,
            "countries": ", ".join(r.countries or []),
            "port_codes": ", ".join(r.port_codes or []),
            "review_status": r.review_status,
            "is_synthetic": r.is_synthetic,
            "retrieved_at": r.retrieved_at,
        }
        for r in rows
    ]


async def _report_suppliers(session: AsyncSession, tenant_id: UUID) -> list[dict[str, Any]]:
    rows = (
        (
            await session.execute(
                select(SupplierModel)
                .where(SupplierModel.tenant_id == tenant_id)
                .order_by(SupplierModel.external_code.asc())
                .limit(2000)
            )
        )
        .scalars()
        .all()
    )
    return [
        {
            "id": r.id,
            "external_code": r.external_code,
            "name": r.name,
            "country_code": r.country_code,
            "criticality": r.criticality,
            "substitutability": r.substitutability,
            "on_time_rate": r.on_time_rate,
            "avg_lead_time_days": r.avg_lead_time_days,
            "data_quality_score": r.data_quality_score,
            "is_synthetic": r.is_synthetic,
        }
        for r in rows
    ]


async def _report_exposure(session: AsyncSession, tenant_id: UUID) -> list[dict[str, Any]]:
    result = await session.execute(
        select(PurchaseOrderModel, SupplierModel.name)
        .join(SupplierModel, SupplierModel.id == PurchaseOrderModel.supplier_id)
        .where(
            PurchaseOrderModel.tenant_id == tenant_id,
            SupplierModel.tenant_id == tenant_id,
            PurchaseOrderModel.status.in_(["open", "in_transit", "delayed"]),
        )
    )
    po_rows = result.all()
    pos = [row[0] for row in po_rows]
    line_map = await load_effective_po_lines(session, tenant_id, pos)
    sku_ids = {ln.sku_id for lines in line_map.values() for ln in lines}
    sku_codes: dict[UUID, str] = {}
    if sku_ids:
        sku_rows = (
            (
                await session.execute(
                    select(SkuModel).where(
                        SkuModel.tenant_id == tenant_id, SkuModel.id.in_(list(sku_ids))
                    )
                )
            )
            .scalars()
            .all()
        )
        sku_codes = {sku.id: sku.sku_code for sku in sku_rows}
    rows: list[dict[str, Any]] = []
    for po, supplier_name in po_rows:
        for line in line_map.get(po.id, []):
            rows.append(
                {
                    "po_number": po.po_number,
                    "supplier_name": supplier_name,
                    "sku_code": sku_codes.get(line.sku_id, str(line.sku_id)),
                    "quantity": line.quantity,
                    "total_value": line.total_value,
                    "currency": line.currency,
                    "expected_delivery_date": line.expected_delivery_date,
                    "status": po.status,
                }
            )
    rows.sort(
        key=lambda r: (
            r["expected_delivery_date"] is None,
            r["expected_delivery_date"] or date.max,
            r["po_number"],
        )
    )
    return rows[:5000]


async def _report_investigations(session: AsyncSession, tenant_id: UUID) -> list[dict[str, Any]]:
    rows = (
        (
            await session.execute(
                select(InvestigationModel)
                .where(InvestigationModel.tenant_id == tenant_id)
                .order_by(InvestigationModel.created_at.desc())
                .limit(2000)
            )
        )
        .scalars()
        .all()
    )
    return [
        {
            "id": r.id,
            "event_id": r.event_id,
            "status": r.status,
            "stage": r.stage,
            "confidence": r.confidence,
            "has_conflicts": r.has_conflicts,
            "engine_mode": r.engine_mode,
            "tokens_used": r.tokens_used,
            "steps_executed": r.steps_executed,
            "created_at": r.created_at,
        }
        for r in rows
    ]


async def _report_scenarios(session: AsyncSession, tenant_id: UUID) -> list[dict[str, Any]]:
    rows = (
        (
            await session.execute(
                select(ScenarioRunModel)
                .where(ScenarioRunModel.tenant_id == tenant_id)
                .order_by(ScenarioRunModel.created_at.desc())
                .limit(2000)
            )
        )
        .scalars()
        .all()
    )
    return [
        {
            "id": r.id,
            "name": r.name,
            "formula_version": r.formula_version,
            "missing_inputs": ", ".join(r.missing_inputs or []),
            "created_at": r.created_at,
        }
        for r in rows
    ]


async def _report_recommendations(session: AsyncSession, tenant_id: UUID) -> list[dict[str, Any]]:
    rows = (
        (
            await session.execute(
                select(RecommendationModel)
                .where(RecommendationModel.tenant_id == tenant_id)
                .order_by(RecommendationModel.weighted_score.desc())
                .limit(2000)
            )
        )
        .scalars()
        .all()
    )
    return [
        {
            "id": r.id,
            "option_key": r.option_key,
            "title": r.title,
            "action_type": r.action_type,
            "weighted_score": r.weighted_score,
            "estimated_cost_usd": r.estimated_cost_usd,
            "time_to_effect_days": r.time_to_effect_days,
            "requires_approval": r.requires_approval,
            "decision_status": r.decision_status,
        }
        for r in rows
    ]


async def _report_monitoring(session: AsyncSession, tenant_id: UUID) -> list[dict[str, Any]]:
    result = await session.execute(
        select(MonitoringAlertModel, MonitoringRuleModel.name)
        .join(MonitoringRuleModel, MonitoringRuleModel.id == MonitoringAlertModel.rule_id)
        .where(
            MonitoringAlertModel.tenant_id == tenant_id,
            MonitoringRuleModel.tenant_id == tenant_id,
        )
        .order_by(MonitoringAlertModel.triggered_at.desc())
        .limit(2000)
    )
    return [
        {
            "id": alert.id,
            "rule_name": rule_name,
            "title": alert.title,
            "severity": alert.severity,
            "status": alert.status,
            "dedup_key": alert.dedup_key,
            "triggered_at": alert.triggered_at,
            "acknowledged_at": alert.acknowledged_at,
            "resolved_at": alert.resolved_at,
        }
        for alert, rule_name in result.all()
    ]


async def _report_decisions(session: AsyncSession, tenant_id: UUID) -> list[dict[str, Any]]:
    rows = (
        (
            await session.execute(
                select(ActionRequestModel)
                .where(ActionRequestModel.tenant_id == tenant_id)
                .order_by(ActionRequestModel.created_at.desc())
                .limit(2000)
            )
        )
        .scalars()
        .all()
    )
    return [
        {
            "id": r.id,
            "action_type": r.action_type,
            "approval_status": r.approval_status,
            "execution_status": r.execution_status,
            "verification_status": r.verification_status,
            "dry_run": r.dry_run,
            "attempts": r.attempts,
            "created_at": r.created_at,
        }
        for r in rows
    ]


_REPORT_BUILDERS = {
    "events": _report_events,
    "suppliers": _report_suppliers,
    "exposure": _report_exposure,
    "investigations": _report_investigations,
    "scenarios": _report_scenarios,
    "recommendations": _report_recommendations,
    "monitoring": _report_monitoring,
    "decisions": _report_decisions,
}


async def build_report(session: AsyncSession, tenant_id: UUID, key: str) -> ReportResponse:
    """Generate a tenant-scoped report snapshot with lineage metadata."""
    definition = get_report_definition(key)
    builder = _REPORT_BUILDERS.get(key)
    if definition is None or builder is None:
        raise NotFoundError("Report definition not found.")
    rows = await builder(session, tenant_id)
    generated_at = datetime.now(UTC)
    synthetic_rows = sum(1 for row in rows if row.get("is_synthetic") is True)
    limitations = [
        "Deterministic tenant-scoped snapshot generated from live relational records.",
        "Synthetic fixture rows are explicitly flagged and are not real operational data.",
        "No predictive accuracy or financial assurance is implied by this report.",
    ]
    if synthetic_rows:
        limitations.append(f"Report includes {synthetic_rows} synthetic fixture row(s).")
    return ReportResponse(
        report_type=key,
        title=definition.title,
        generated_at=generated_at,
        tenant_id=tenant_id,
        data_scope="tenant_scoped",
        columns=list(definition.columns),
        rows=rows,
        row_count=len(rows),
        lineage={
            "report_key": key,
            "builder": builder.__name__,
            "row_count": len(rows),
            "synthetic_rows": synthetic_rows,
            "tenant_scoped": True,
            "generated_at": generated_at.isoformat(),
            "csv_safe_columns": sorted(_CSV_SAFE_COLUMNS),
            "formula_neutralization": "leading = + - @ tab CR prefixed with apostrophe",
        },
        limitations=limitations,
    )


def render_report_csv(report: ReportResponse) -> str:
    """Render a report response as formula-injection-neutralized CSV."""
    return render_csv(report.columns, report.rows)


__all__ = ["build_report", "neutralize_csv_cell", "render_report_csv"]
