"""Read helpers resolving canonical purchase-order lines with legacy fallback."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from tradeshock_database.supply_chain_models import PurchaseOrderLineModel, PurchaseOrderModel


@dataclass(frozen=True, slots=True)
class EffectivePoLine:
    """Canonical line view; legacy single-line POs synthesize one row."""

    purchase_order_id: UUID
    sku_id: UUID
    quantity: Decimal | None
    unit_cost: Decimal | None
    currency: str | None
    total_value: Decimal | None
    expected_delivery_date: date | None
    line_number: int = 1
    is_legacy_fallback: bool = False


async def load_effective_po_lines(
    session: AsyncSession,
    tenant_id: UUID,
    purchase_orders: Sequence[PurchaseOrderModel],
) -> dict[UUID, list[EffectivePoLine]]:
    """Return effective lines per PO, using canonical lines and legacy fallback.

    Prefers persisted ``purchase_order_lines`` whenever present. A PO without
    lines (e.g. a row pre-dating migration 0008 backfill in a test DB) falls
    back to its legacy embedded single-SKU fields.
    """
    if not purchase_orders:
        return {}
    po_ids = [po.id for po in purchase_orders]
    lines_by_po: dict[UUID, list[EffectivePoLine]] = {}
    # Avoid oversized IN clauses on SQLite/Postgres parameter limits.
    for start in range(0, len(po_ids), 400):
        chunk = po_ids[start : start + 400]
        rows = (
            (
                await session.execute(
                    select(PurchaseOrderLineModel)
                    .where(
                        PurchaseOrderLineModel.tenant_id == tenant_id,
                        PurchaseOrderLineModel.purchase_order_id.in_(chunk),
                    )
                    .order_by(
                        PurchaseOrderLineModel.purchase_order_id.asc(),
                        PurchaseOrderLineModel.line_number.asc(),
                    )
                )
            )
            .scalars()
            .all()
        )
        for row in rows:
            lines_by_po.setdefault(row.purchase_order_id, []).append(
                EffectivePoLine(
                    purchase_order_id=row.purchase_order_id,
                    sku_id=row.sku_id,
                    quantity=row.quantity,
                    unit_cost=row.unit_cost,
                    currency=row.currency,
                    total_value=row.total_value,
                    expected_delivery_date=row.expected_delivery_date,
                    line_number=row.line_number,
                )
            )
    result: dict[UUID, list[EffectivePoLine]] = {}
    for po in purchase_orders:
        lines = lines_by_po.get(po.id)
        if lines:
            result[po.id] = lines
        else:
            result[po.id] = [
                EffectivePoLine(
                    purchase_order_id=po.id,
                    sku_id=po.sku_id,
                    quantity=po.quantity,
                    unit_cost=po.unit_cost,
                    currency=po.currency,
                    total_value=po.total_value,
                    expected_delivery_date=po.expected_delivery_date,
                    line_number=1,
                    is_legacy_fallback=True,
                )
            ]
    return result


def po_total_value(lines: list[EffectivePoLine]) -> Decimal | None:
    """Sum line totals only when every line has a known total."""
    if not lines:
        return None
    if any(line.total_value is None for line in lines):
        return None
    return sum((line.total_value for line in lines if line.total_value is not None), Decimal("0"))
