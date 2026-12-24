"""Shared exposure computation, explanation lineage, and portfolio overview services."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from tradeshock_contracts.intelligence import (
    ExposureExplanationMatch,
    ExposureExplanationResponse,
    ExposureGapItem,
    ExposureOverviewResponse,
    SupplierExposureSummary,
)
from tradeshock_contracts.lifecycle import (
    ExposureGapResponse,
    ExposureMatchResponse,
    ExposureResponse,
)
from tradeshock_database.lifecycle_models import EventModel
from tradeshock_database.supply_chain_models import (
    CustomerCommitmentModel,
    InventoryPositionModel,
    PurchaseOrderModel,
    ShipmentModel,
    SkuModel,
    SupplierContractModel,
    SupplierModel,
    SupplierSiteModel,
)
from tradeshock_domain.exposure import EventSnapshot, SupplierSnapshot, map_event_exposure
from tradeshock_domain.impact import SkuExposureInput

LINEAGE_FORMULA_VERSION = "exposure_explain_v1"


async def compute_exposure(
    session: AsyncSession, tenant_id: UUID, event: EventModel
) -> tuple[ExposureResponse, list[UUID]]:
    """Deterministically map an event to affected suppliers and open PO exposure."""
    sup_rows = (
        (await session.execute(select(SupplierModel).where(SupplierModel.tenant_id == tenant_id)))
        .scalars()
        .all()
    )
    site_rows = (
        (
            await session.execute(
                select(SupplierSiteModel).where(SupplierSiteModel.tenant_id == tenant_id)
            )
        )
        .scalars()
        .all()
    )
    sites_by_sup: dict[UUID, list[tuple[str | None, str | None, str | None]]] = {}
    for st in site_rows:
        sites_by_sup.setdefault(st.supplier_id, []).append(
            (st.country_code, st.region, st.port_code)
        )
    snapshots = [
        SupplierSnapshot(
            id=str(s.id),
            name=s.name,
            country_code=s.country_code,
            criticality=s.criticality,
            substitutability=s.substitutability,
            sites=tuple(sites_by_sup.get(s.id, [])),
        )
        for s in sup_rows
    ]
    ev_snap = EventSnapshot(
        id=str(event.id),
        title=event.title,
        category=event.category,
        severity=event.severity,
        countries=tuple(event.countries),
        port_codes=tuple(event.port_codes),
        mentioned_supplier_names=tuple(
            s.name for s in sup_rows if s.name.lower() in event.title.lower()
        ),
    )
    mapped = map_event_exposure(ev_snap, snapshots)
    sup_ids = [UUID(m.supplier_id) for m in mapped.affected_suppliers]

    po_count = 0
    po_value: Decimal | None = None
    sku_codes: list[str] = []
    if sup_ids:
        pos = (
            (
                await session.execute(
                    select(PurchaseOrderModel).where(
                        PurchaseOrderModel.tenant_id == tenant_id,
                        PurchaseOrderModel.supplier_id.in_(sup_ids),
                        PurchaseOrderModel.status.in_(["open", "in_transit", "delayed"]),
                    )
                )
            )
            .scalars()
            .all()
        )
        po_count = len(pos)
        vals = [p.total_value for p in pos if p.total_value is not None]
        po_value = sum(vals, Decimal("0.00")) if vals else None
        sku_ids = list({p.sku_id for p in pos})
        if sku_ids:
            skus = (
                (
                    await session.execute(
                        select(SkuModel).where(
                            SkuModel.tenant_id == tenant_id, SkuModel.id.in_(sku_ids)
                        )
                    )
                )
                .scalars()
                .all()
            )
            sku_codes = sorted({k.sku_code for k in skus})

    resp = ExposureResponse(
        event_id=event.id,
        overall_confidence=mapped.overall_confidence,
        affected_suppliers=[
            ExposureMatchResponse(
                supplier_id=m.supplier_id,
                supplier_name=m.supplier_name,
                exposure_type=m.exposure_type,
                confidence=m.confidence,
                reasons=list(m.reasons),
                criticality=m.criticality,
                substitutability=m.substitutability,
            )
            for m in mapped.affected_suppliers
        ],
        affected_po_count=po_count,
        affected_po_value=po_value,
        affected_sku_codes=sku_codes,
        gaps=[
            ExposureGapResponse(
                entity_type=g.entity_type,
                entity_id=g.entity_id,
                missing_reason=g.missing_reason,
            )
            for g in mapped.gaps
        ],
    )
    return resp, sup_ids


async def collect_sku_inputs(
    session: AsyncSession, tenant_id: UUID, sup_ids: list[UUID], disruption_days: int
) -> list[SkuExposureInput]:
    """Collect deterministic per-SKU impact inputs for affected suppliers."""
    if not sup_ids:
        return []
    pos = (
        (
            await session.execute(
                select(PurchaseOrderModel).where(
                    PurchaseOrderModel.tenant_id == tenant_id,
                    PurchaseOrderModel.supplier_id.in_(sup_ids),
                    PurchaseOrderModel.status.in_(["open", "in_transit", "delayed"]),
                )
            )
        )
        .scalars()
        .all()
    )
    if not pos:
        return []
    sku_ids = list({p.sku_id for p in pos})
    skus = {
        k.id: k
        for k in (
            await session.execute(
                select(SkuModel).where(SkuModel.tenant_id == tenant_id, SkuModel.id.in_(sku_ids))
            )
        )
        .scalars()
        .all()
    }
    invs = {
        i.sku_id: i
        for i in (
            await session.execute(
                select(InventoryPositionModel).where(
                    InventoryPositionModel.tenant_id == tenant_id,
                    InventoryPositionModel.sku_id.in_(sku_ids),
                )
            )
        )
        .scalars()
        .all()
    }
    grouped_qty: dict[UUID, Decimal] = {}
    grouped_val: dict[UUID, Decimal] = {}
    for po in pos:
        if po.quantity is not None:
            grouped_qty[po.sku_id] = grouped_qty.get(po.sku_id, Decimal("0")) + po.quantity
        if po.total_value is not None:
            grouped_val[po.sku_id] = grouped_val.get(po.sku_id, Decimal("0")) + po.total_value

    items: list[SkuExposureInput] = []
    for sku_id in sku_ids:
        sku = skus.get(sku_id)
        if sku is None:
            continue
        inv = invs.get(sku_id)
        available = (
            inv.on_hand_qty - (inv.reserved_qty or Decimal("0"))
            if inv and inv.on_hand_qty is not None
            else None
        )
        items.append(
            SkuExposureInput(
                sku_code=sku.sku_code,
                available_inventory=available,
                avg_daily_demand=inv.avg_daily_demand if inv else None,
                unit_cost=sku.unit_cost,
                selling_price=sku.selling_price,
                currency=sku.currency,
                affected_po_qty=grouped_qty.get(sku_id),
                affected_po_value=grouped_val.get(sku_id),
                disruption_days=disruption_days,
            )
        )
    return items


async def explain_event_exposure(
    session: AsyncSession, tenant_id: UUID, event: EventModel
) -> ExposureExplanationResponse:
    """Return exposure explanation with supplier, contract, PO, and commitment lineage."""
    exposure, sup_ids = await compute_exposure(session, tenant_id, event)
    suppliers = {
        s.id: s
        for s in (
            (
                await session.execute(
                    select(SupplierModel).where(SupplierModel.tenant_id == tenant_id)
                )
            )
            .scalars()
            .all()
        )
    }
    pos = (
        (
            await session.execute(
                select(PurchaseOrderModel).where(
                    PurchaseOrderModel.tenant_id == tenant_id,
                    PurchaseOrderModel.supplier_id.in_(sup_ids),
                    PurchaseOrderModel.status.in_(["open", "in_transit", "delayed"]),
                )
            )
        )
        .scalars()
        .all()
        if sup_ids
        else []
    )
    pos_by_supplier: dict[UUID, list[PurchaseOrderModel]] = {}
    for po in pos:
        pos_by_supplier.setdefault(po.supplier_id, []).append(po)

    contracts = (
        (
            await session.execute(
                select(SupplierContractModel).where(
                    SupplierContractModel.tenant_id == tenant_id,
                    SupplierContractModel.supplier_id.in_(sup_ids),
                    SupplierContractModel.status == "active",
                )
            )
        )
        .scalars()
        .all()
        if sup_ids
        else []
    )
    contracts_by_supplier: dict[UUID, list[str]] = {}
    for c in contracts:
        contracts_by_supplier.setdefault(c.supplier_id, []).append(c.contract_ref)

    skus = {
        k.id: k
        for k in (
            (await session.execute(select(SkuModel).where(SkuModel.tenant_id == tenant_id)))
            .scalars()
            .all()
        )
    }
    commitments = (
        (
            await session.execute(
                select(CustomerCommitmentModel).where(
                    CustomerCommitmentModel.tenant_id == tenant_id,
                    CustomerCommitmentModel.status == "open",
                )
            )
        )
        .scalars()
        .all()
    )

    matches: list[ExposureExplanationMatch] = []
    total_commitment_quantity = Decimal("0")
    has_any_commitment = False
    for match in exposure.affected_suppliers:
        sup_uuid = UUID(match.supplier_id)
        sup = suppliers.get(sup_uuid)
        supplier_pos = pos_by_supplier.get(sup_uuid, [])
        po_count = len(supplier_pos)
        po_vals = [p.total_value for p in supplier_pos if p.total_value is not None]
        po_value = sum(po_vals, Decimal("0.00")) if po_vals else None
        sku_ids = {p.sku_id for p in supplier_pos}
        sku_codes = sorted({skus[sid].sku_code for sid in sku_ids if sid in skus})
        sup_commitments = [c for c in commitments if c.sku_id in sku_ids and c.quantity is not None]
        commitment_qty = sum(
            (c.quantity for c in sup_commitments if c.quantity is not None), Decimal("0")
        )
        if sup_commitments:
            has_any_commitment = True
            total_commitment_quantity += commitment_qty
        matches.append(
            ExposureExplanationMatch(
                supplier_id=sup_uuid,
                supplier_name=match.supplier_name,
                country_code=sup.country_code if sup else None,
                criticality=match.criticality,
                substitutability=match.substitutability,
                exposure_type=match.exposure_type,
                confidence=match.confidence,
                reasons=list(match.reasons),
                open_po_count=po_count,
                open_po_value=po_value,
                affected_sku_codes=sku_codes,
                active_contract_refs=sorted(contracts_by_supplier.get(sup_uuid, [])),
                customer_commitments_count=len(sup_commitments),
                customer_commitments_quantity=(commitment_qty if sup_commitments else None),
            )
        )
    return ExposureExplanationResponse(
        event_id=event.id,
        event_title=event.title,
        overall_confidence=exposure.overall_confidence,
        lineage_formula=LINEAGE_FORMULA_VERSION,
        matches=matches,
        total_open_po_value=exposure.affected_po_value,
        total_customer_commitment_quantity=(
            total_commitment_quantity if has_any_commitment else None
        ),
        gaps=[
            ExposureGapItem(
                entity_type=g.entity_type,
                entity_id=g.entity_id,
                missing_reason=g.missing_reason,
            )
            for g in exposure.gaps
        ],
    )


async def exposure_overview(session: AsyncSession, tenant_id: UUID) -> ExposureOverviewResponse:
    """Build tenant portfolio exposure summary from persisted records."""
    suppliers = (
        (await session.execute(select(SupplierModel).where(SupplierModel.tenant_id == tenant_id)))
        .scalars()
        .all()
    )
    pos = (
        (
            await session.execute(
                select(PurchaseOrderModel).where(
                    PurchaseOrderModel.tenant_id == tenant_id,
                    PurchaseOrderModel.status.in_(["open", "in_transit", "delayed"]),
                )
            )
        )
        .scalars()
        .all()
    )
    shipments = (
        (await session.execute(select(ShipmentModel).where(ShipmentModel.tenant_id == tenant_id)))
        .scalars()
        .all()
    )
    po_by_id = {p.id: p for p in pos}
    inventory = (
        (
            await session.execute(
                select(InventoryPositionModel).where(InventoryPositionModel.tenant_id == tenant_id)
            )
        )
        .scalars()
        .all()
    )
    inv_by_sku: dict[UUID, InventoryPositionModel] = {}
    for inv in inventory:
        inv_by_sku[inv.sku_id] = inv

    pos_by_supplier: dict[UUID, list[PurchaseOrderModel]] = {}
    for po in pos:
        pos_by_supplier.setdefault(po.supplier_id, []).append(po)

    active_ship: dict[UUID, list[ShipmentModel]] = {}
    for sh in shipments:
        linked_po = po_by_id.get(sh.purchase_order_id)
        if linked_po is None:
            continue
        active_ship.setdefault(linked_po.supplier_id, []).append(sh)

    summaries: list[SupplierExposureSummary] = []
    for sup in suppliers:
        supplier_pos = pos_by_supplier.get(sup.id, [])
        vals = [p.total_value for p in supplier_pos if p.total_value is not None]
        total_value = sum(vals, Decimal("0.00")) if vals else None
        supplier_shipments = active_ship.get(sup.id, [])
        delayed = sum(1 for s in supplier_shipments if s.status in {"delayed", "customs_hold"})
        coverage_values: list[Decimal] = []
        for po in supplier_pos:
            position = inv_by_sku.get(po.sku_id)
            if position is None or position.on_hand_qty is None or not position.avg_daily_demand:
                continue
            available = position.on_hand_qty - (position.reserved_qty or Decimal("0"))
            coverage_values.append(
                (available / position.avg_daily_demand).quantize(Decimal("0.01"))
            )
        lowest_coverage = min(coverage_values) if coverage_values else None
        flags: list[str] = []
        if sup.criticality == "critical":
            flags.append("critical_supplier")
        if sup.substitutability == "single_source":
            flags.append("single_source")
        if delayed > 0:
            flags.append("delayed_shipments")
        if lowest_coverage is not None and lowest_coverage < Decimal("7"):
            flags.append("low_inventory_coverage")
        if sup.on_time_rate is not None and sup.on_time_rate < Decimal("0.85"):
            flags.append("low_on_time_rate")
        summaries.append(
            SupplierExposureSummary(
                supplier_id=sup.id,
                supplier_name=sup.name,
                country_code=sup.country_code,
                criticality=sup.criticality,
                substitutability=sup.substitutability,
                open_po_count=len(supplier_pos),
                open_po_value=total_value,
                active_shipment_count=len(supplier_shipments),
                delayed_shipment_count=delayed,
                lowest_coverage_days=lowest_coverage,
                risk_flags=flags,
            )
        )
    summaries.sort(
        key=lambda s: (
            -(s.open_po_value or Decimal("0")),
            s.supplier_name,
        )
    )
    all_vals = [p.total_value for p in pos if p.total_value is not None]
    return ExposureOverviewResponse(
        total_suppliers=len(suppliers),
        total_open_po_count=len(pos),
        total_open_po_value=sum(all_vals, Decimal("0.00")) if all_vals else None,
        delayed_shipment_count=sum(1 for s in shipments if s.status in {"delayed", "customs_hold"}),
        suppliers=summaries,
        generated_at=datetime.now(UTC),
    )
