"""Phase 1 FastAPI routes for tenant-scoped supply-chain domain & imports."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from tradeshock_api.deps import get_auth_context, get_db_session, require_min_role
from tradeshock_contracts.supply_chain import (
    ImportBatchResponse,
    ImportRowError,
    InventoryResponse,
    InventoryUpsertRequest,
    ProductCreateRequest,
    PurchaseOrderCreateRequest,
    PurchaseOrderLineResponse,
    PurchaseOrderResponse,
    SeedDemoResponse,
    ShipmentCreateRequest,
    ShipmentResponse,
    SkuResponse,
    SupplierCreateRequest,
    SupplierImportRequest,
    SupplierResponse,
    SupplierSiteResponse,
)
from tradeshock_database.repositories import AuditRepository
from tradeshock_database.supply_chain_models import (
    InventoryPositionModel,
    PurchaseOrderLineModel,
    PurchaseOrderModel,
    ShipmentModel,
    SupplierModel,
)
from tradeshock_database.supply_chain_repo import SupplyChainRepository
from tradeshock_domain.auth import AuthContext, Role

router = APIRouter(prefix="/api/v1", tags=["supply-chain"])


def _to_supplier(m: SupplierModel) -> SupplierResponse:
    return SupplierResponse(
        id=m.id,
        tenant_id=m.tenant_id,
        external_code=m.external_code,
        name=m.name,
        normalized_name=m.normalized_name,
        country_code=m.country_code,
        criticality=m.criticality,
        substitutability=m.substitutability,
        on_time_rate=m.on_time_rate,
        avg_lead_time_days=m.avg_lead_time_days,
        data_quality_score=m.data_quality_score,
        missing_fields=list(m.missing_fields),
        source_type=m.source_type,
        is_synthetic=m.is_synthetic,
        duplicate_of_supplier_id=m.duplicate_of_supplier_id,
        match_confidence=m.match_confidence,
        version=m.version,
        created_at=m.created_at,
    )


def _to_po_line(line: PurchaseOrderLineModel) -> PurchaseOrderLineResponse:
    return PurchaseOrderLineResponse(
        id=line.id,
        tenant_id=line.tenant_id,
        purchase_order_id=line.purchase_order_id,
        line_number=line.line_number,
        sku_id=line.sku_id,
        quantity=line.quantity,
        unit_cost=line.unit_cost,
        currency=line.currency,
        total_value=line.total_value,
        expected_delivery_date=line.expected_delivery_date,
        missing_fields=list(line.missing_fields),
        is_synthetic=line.is_synthetic,
    )


def _to_po(
    m: PurchaseOrderModel, lines: list[PurchaseOrderLineModel] | None = None
) -> PurchaseOrderResponse:
    return PurchaseOrderResponse(
        id=m.id,
        tenant_id=m.tenant_id,
        po_number=m.po_number,
        supplier_id=m.supplier_id,
        sku_id=m.sku_id,
        quantity=m.quantity,
        unit_cost=m.unit_cost,
        currency=m.currency,
        total_value=m.total_value,
        expected_delivery_date=m.expected_delivery_date,
        status=m.status,
        missing_fields=list(m.missing_fields),
        is_synthetic=m.is_synthetic,
        lines=[_to_po_line(ln) for ln in (lines or [])],
    )


def _to_inv(m: InventoryPositionModel) -> InventoryResponse:
    available = m.on_hand_qty - (m.reserved_qty or 0) if m.on_hand_qty is not None else None
    return InventoryResponse(
        id=m.id,
        tenant_id=m.tenant_id,
        sku_id=m.sku_id,
        location=m.location,
        on_hand_qty=m.on_hand_qty,
        reserved_qty=m.reserved_qty,
        available_qty=available,
        avg_daily_demand=m.avg_daily_demand,
        safety_stock_days=m.safety_stock_days,
        reorder_point=m.reorder_point,
        missing_fields=list(m.missing_fields),
        is_synthetic=m.is_synthetic,
    )


def _to_shipment(m: ShipmentModel) -> ShipmentResponse:
    return ShipmentResponse(
        id=m.id,
        tenant_id=m.tenant_id,
        shipment_ref=m.shipment_ref,
        purchase_order_id=m.purchase_order_id,
        carrier=m.carrier,
        origin_port=m.origin_port,
        dest_port=m.dest_port,
        eta_date=m.eta_date,
        actual_delivery_date=m.actual_delivery_date,
        status=m.status,
        is_synthetic=m.is_synthetic,
    )


@router.get("/suppliers", response_model=list[SupplierResponse])
async def list_suppliers(
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[SupplierResponse]:
    repo = SupplyChainRepository(session, ctx.tenant_id)
    return [_to_supplier(m) for m in await repo.list_suppliers()]


@router.post("/suppliers", response_model=SupplierResponse, status_code=status.HTTP_201_CREATED)
async def create_supplier(
    body: SupplierCreateRequest,
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ANALYST))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> SupplierResponse:
    repo = SupplyChainRepository(session, ctx.tenant_id)
    supplier, _ = await repo.create_supplier(body)
    await session.commit()
    return _to_supplier(supplier)


@router.get("/supplier-sites", response_model=list[SupplierSiteResponse])
async def list_supplier_sites(
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    supplier_id: UUID | None = None,
) -> list[SupplierSiteResponse]:
    repo = SupplyChainRepository(session, ctx.tenant_id)
    sites = await repo.list_supplier_sites(supplier_id=supplier_id)
    return [
        SupplierSiteResponse(
            id=s.id,
            tenant_id=s.tenant_id,
            supplier_id=s.supplier_id,
            site_name=s.site_name,
            country_code=s.country_code,
            region=s.region,
            port_code=s.port_code,
            is_synthetic=s.is_synthetic,
        )
        for s in sites
    ]


@router.post(
    "/imports/suppliers", response_model=ImportBatchResponse, status_code=status.HTTP_201_CREATED
)
async def import_suppliers(
    body: SupplierImportRequest,
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ANALYST))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ImportBatchResponse:
    repo = SupplyChainRepository(session, ctx.tenant_id)
    try:
        batch = await repo.import_suppliers(body)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    audit = AuditRepository(session)
    await audit.record(
        event_type="business.suppliers_imported",
        outcome="success",
        correlation_id=ctx.correlation_id,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user_id,
        payload_hash=batch.content_hash,
        metadata={
            "total_rows": batch.total_rows,
            "accepted_rows": batch.accepted_rows,
            "duplicate_rows": batch.duplicate_rows,
            "error_rows": batch.error_rows,
        },
    )
    await session.commit()
    return ImportBatchResponse(
        id=batch.id,
        tenant_id=batch.tenant_id,
        entity_type=batch.entity_type,
        source_format=batch.source_format,
        source_name=batch.source_name,
        content_hash=batch.content_hash,
        total_rows=batch.total_rows,
        accepted_rows=batch.accepted_rows,
        duplicate_rows=batch.duplicate_rows,
        error_rows=batch.error_rows,
        errors=[ImportRowError.model_validate(e) for e in batch.errors_json],
        data_quality_score=batch.data_quality_score,
        is_synthetic=batch.is_synthetic,
        created_at=batch.created_at,
    )


@router.post("/skus", response_model=SkuResponse, status_code=status.HTTP_201_CREATED)
async def create_sku(
    body: ProductCreateRequest,
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ANALYST))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> SkuResponse:
    repo = SupplyChainRepository(session, ctx.tenant_id)
    product, sku = await repo.create_product_sku(body)
    await session.commit()
    return SkuResponse(
        id=sku.id,
        tenant_id=sku.tenant_id,
        product_id=product.id,
        product_name=product.name,
        category=product.category,
        sku_code=sku.sku_code,
        unit=sku.unit,
        unit_cost=sku.unit_cost,
        currency=sku.currency,
        selling_price=sku.selling_price,
        data_quality_score=sku.data_quality_score,
        missing_fields=list(sku.missing_fields),
        is_synthetic=sku.is_synthetic,
    )


@router.get("/skus", response_model=list[SkuResponse])
async def list_skus(
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[SkuResponse]:
    repo = SupplyChainRepository(session, ctx.tenant_id)
    rows = await repo.list_skus()
    return [
        SkuResponse(
            id=sku.id,
            tenant_id=sku.tenant_id,
            product_id=product.id,
            product_name=product.name,
            category=product.category,
            sku_code=sku.sku_code,
            unit=sku.unit,
            unit_cost=sku.unit_cost,
            currency=sku.currency,
            selling_price=sku.selling_price,
            data_quality_score=sku.data_quality_score,
            missing_fields=list(sku.missing_fields),
            is_synthetic=sku.is_synthetic,
        )
        for sku, product in rows
    ]


@router.post(
    "/purchase-orders", response_model=PurchaseOrderResponse, status_code=status.HTTP_201_CREATED
)
async def create_purchase_order(
    body: PurchaseOrderCreateRequest,
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ANALYST))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> PurchaseOrderResponse:
    repo = SupplyChainRepository(session, ctx.tenant_id)
    po, lines = await repo.create_purchase_order(body)
    await session.commit()
    return _to_po(po, lines)


@router.get("/purchase-orders", response_model=list[PurchaseOrderResponse])
async def list_purchase_orders(
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[PurchaseOrderResponse]:
    repo = SupplyChainRepository(session, ctx.tenant_id)
    return [_to_po(m, lines) for m, lines in await repo.list_purchase_orders_with_lines()]


@router.post("/inventory", response_model=InventoryResponse, status_code=status.HTTP_200_OK)
async def upsert_inventory(
    body: InventoryUpsertRequest,
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ANALYST))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> InventoryResponse:
    repo = SupplyChainRepository(session, ctx.tenant_id)
    inv = await repo.upsert_inventory(body)
    await session.commit()
    return _to_inv(inv)


@router.get("/inventory", response_model=list[InventoryResponse])
async def list_inventory(
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[InventoryResponse]:
    repo = SupplyChainRepository(session, ctx.tenant_id)
    return [_to_inv(m) for m in await repo.list_inventory()]


@router.post("/shipments", response_model=ShipmentResponse, status_code=status.HTTP_201_CREATED)
async def create_shipment(
    body: ShipmentCreateRequest,
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ANALYST))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ShipmentResponse:
    repo = SupplyChainRepository(session, ctx.tenant_id)
    shipment = await repo.create_shipment(body)
    await session.commit()
    return _to_shipment(shipment)


@router.get("/shipments", response_model=list[ShipmentResponse])
async def list_shipments(
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[ShipmentResponse]:
    repo = SupplyChainRepository(session, ctx.tenant_id)
    return [_to_shipment(m) for m in await repo.list_shipments()]


@router.post(
    "/imports/seed-synthetic-demo",
    response_model=SeedDemoResponse,
    status_code=status.HTTP_201_CREATED,
)
async def seed_synthetic_demo(
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ADMIN))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> SeedDemoResponse:
    repo = SupplyChainRepository(session, ctx.tenant_id)
    result = await repo.seed_synthetic_demo()
    await session.commit()
    return result
