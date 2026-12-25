"""Tenant-scoped supply-chain repository, CSV/JSON import, and synthetic seeding."""

from __future__ import annotations

import csv
import io
import json
from datetime import timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from tradeshock_contracts.supply_chain import (
    ImportRowError,
    InventoryUpsertRequest,
    ProductCreateRequest,
    PurchaseOrderCreateRequest,
    PurchaseOrderLineInput,
    SeedDemoResponse,
    ShipmentCreateRequest,
    SupplierCreateRequest,
    SupplierImportRequest,
)
from tradeshock_database.repositories import TenantScopedRepository
from tradeshock_database.supply_chain_models import (
    ImportBatchModel,
    InventoryPositionModel,
    MaterialModel,
    ProductModel,
    PurchaseOrderLineModel,
    PurchaseOrderModel,
    RecordVersionModel,
    ShipmentModel,
    SkuModel,
    SupplierModel,
    SupplierProductModel,
    SupplierSiteModel,
)
from tradeshock_domain.errors import NotFoundError
from tradeshock_domain.idempotency import compute_payload_hash
from tradeshock_domain.supply_chain import (
    SupplierMatchCandidate,
    normalize_country_code,
    normalize_currency_code,
    normalize_supplier_name,
    normalize_unit,
    resolve_supplier_match,
    score_record_quality,
)
from tradeshock_domain.synthetic import generate_disruption_demo_dataset

_MAX_IMPORT_ROWS = 1000
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _neutralize_csv_value(value: Any) -> Any:
    if isinstance(value, str) and value.startswith(_FORMULA_PREFIXES):
        return f"'{value}"
    return value


class SupplyChainRepository(TenantScopedRepository):
    """Tenant-isolated operations for Phase 1 supply-chain entities."""

    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        super().__init__(session, tenant_id)

    async def _record_version(
        self,
        *,
        entity_type: str,
        entity_id: UUID,
        version: int,
        snapshot: dict[str, Any],
        reason: str = "created",
    ) -> None:
        self._session.add(
            RecordVersionModel(
                tenant_id=self._tenant_id,
                entity_type=entity_type,
                entity_id=entity_id,
                version=version,
                snapshot=snapshot,
                reason=reason,
            )
        )

    async def _supplier_candidates(self) -> list[SupplierMatchCandidate]:
        rows = (
            (
                await self._session.execute(
                    select(SupplierModel).where(SupplierModel.tenant_id == self._tenant_id)
                )
            )
            .scalars()
            .all()
        )
        return [
            SupplierMatchCandidate(
                supplier_id=str(r.id),
                external_code=r.external_code,
                normalized_name=r.normalized_name,
                country_code=r.country_code,
            )
            for r in rows
        ]

    async def create_supplier(
        self,
        req: SupplierCreateRequest,
        *,
        import_batch_id: UUID | None = None,
    ) -> tuple[SupplierModel, bool]:
        """Create a supplier with normalization, dedup detection, quality score, and versioning."""
        candidates = await self._supplier_candidates()
        match = resolve_supplier_match(
            name=req.name,
            external_code=req.external_code,
            country_code=req.country_code,
            candidates=candidates,
        )
        country = normalize_country_code(req.country_code)
        quality = score_record_quality(
            required_fields={"name": req.name, "country_code": country},
            optional_recommended_fields={
                "external_code": req.external_code,
                "on_time_rate": req.on_time_rate,
                "avg_lead_time_days": req.avg_lead_time_days,
            },
        )
        norm_name = normalize_supplier_name(req.name)
        dup_id = UUID(match.matched_supplier_id) if match.matched_supplier_id else None
        supplier = SupplierModel(
            id=uuid4(),
            tenant_id=self._tenant_id,
            external_code=req.external_code.strip() if req.external_code else None,
            name=req.name.strip(),
            normalized_name=norm_name,
            country_code=country,
            criticality=req.criticality,
            substitutability=req.substitutability,
            on_time_rate=req.on_time_rate,
            avg_lead_time_days=req.avg_lead_time_days,
            data_quality_score=quality.score,
            missing_fields=list(quality.missing_fields),
            source_type=req.source_type,
            source_record_id=req.source_record_id,
            import_batch_id=import_batch_id,
            content_hash=compute_payload_hash(req.model_dump(mode="json")),
            is_synthetic=req.is_synthetic,
            duplicate_of_supplier_id=dup_id,
            match_confidence=match.confidence if dup_id else None,
            version=1,
        )
        self._session.add(supplier)
        await self._session.flush()

        if req.site_name:
            self._session.add(
                SupplierSiteModel(
                    id=uuid4(),
                    tenant_id=self._tenant_id,
                    supplier_id=supplier.id,
                    site_name=req.site_name.strip(),
                    country_code=country,
                    region=req.region,
                    port_code=req.port_code.upper() if req.port_code else None,
                    is_synthetic=req.is_synthetic,
                )
            )
            await self._session.flush()

        await self._record_version(
            entity_type="supplier",
            entity_id=supplier.id,
            version=1,
            snapshot={
                "name": supplier.name,
                "country_code": supplier.country_code,
                "criticality": supplier.criticality,
                "match_reason": match.reason,
            },
        )
        return supplier, dup_id is not None

    async def list_suppliers(self) -> list[SupplierModel]:
        stmt = (
            select(SupplierModel)
            .where(SupplierModel.tenant_id == self._tenant_id)
            .order_by(SupplierModel.created_at.desc())
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def list_supplier_sites(self, supplier_id: UUID | None = None) -> list[SupplierSiteModel]:
        stmt = select(SupplierSiteModel).where(SupplierSiteModel.tenant_id == self._tenant_id)
        if supplier_id is not None:
            stmt = stmt.where(SupplierSiteModel.supplier_id == supplier_id)
        return list((await self._session.execute(stmt)).scalars().all())

    async def import_suppliers(self, req: SupplierImportRequest) -> ImportBatchModel:
        """Parse and validate CSV/JSON supplier rows, tracking provenance & row errors."""
        rows: list[dict[str, Any]]
        if req.format == "json":
            raw = json.loads(req.payload)
            if not isinstance(raw, list):
                raise ValueError("JSON import payload must be an array of supplier objects.")
            rows = [r for r in raw if isinstance(r, dict)]
        else:
            reader = csv.DictReader(io.StringIO(req.payload))
            rows = [dict(r) for r in reader]

        if len(rows) > _MAX_IMPORT_ROWS:
            raise ValueError(f"Import exceeds maximum allowed rows ({_MAX_IMPORT_ROWS}).")

        content_hash = compute_payload_hash(req.payload)
        batch = ImportBatchModel(
            id=uuid4(),
            tenant_id=self._tenant_id,
            entity_type="supplier",
            source_format=req.format,
            source_name=req.source_name,
            content_hash=content_hash,
            total_rows=len(rows),
            accepted_rows=0,
            duplicate_rows=0,
            error_rows=0,
            errors_json=[],
            data_quality_score=Decimal("0.00"),
            is_synthetic=req.is_synthetic,
        )
        self._session.add(batch)
        await self._session.flush()

        errors: list[ImportRowError] = []
        scores: list[Decimal] = []
        accepted = 0
        duplicates = 0

        for idx, row in enumerate(rows, start=1):
            cleaned: dict[str, Any] = {
                k: (None if v == "" else _neutralize_csv_value(v))
                for k, v in row.items()
                if k is not None
            }
            cleaned["source_type"] = f"import_{req.format}"
            cleaned["is_synthetic"] = req.is_synthetic or bool(cleaned.get("is_synthetic", False))
            try:
                sup_req = SupplierCreateRequest.model_validate(cleaned)
            except ValidationError as exc:
                first_err = exc.errors()[0]
                errors.append(
                    ImportRowError(
                        row_number=idx,
                        field=".".join(str(p) for p in first_err.get("loc", ())),
                        message=str(first_err.get("msg", "Invalid row")),
                    )
                )
                continue
            supplier, is_dup = await self.create_supplier(sup_req, import_batch_id=batch.id)
            accepted += 1
            if is_dup:
                duplicates += 1
            scores.append(supplier.data_quality_score)

        avg_quality = (
            (sum(scores, Decimal("0")) / Decimal(len(scores))).quantize(Decimal("0.01"))
            if scores
            else Decimal("0.00")
        )
        batch.accepted_rows = accepted
        batch.duplicate_rows = duplicates
        batch.error_rows = len(errors)
        batch.errors_json = [e.model_dump() for e in errors]
        batch.data_quality_score = avg_quality
        await self._session.flush()
        return batch

    async def create_product_sku(self, req: ProductCreateRequest) -> tuple[ProductModel, SkuModel]:
        """Create a Product, optional Material, SKU, and supplier link."""
        currency = normalize_currency_code(req.currency)
        unit = normalize_unit(req.unit)
        quality = score_record_quality(
            required_fields={
                "sku_code": req.sku_code,
                "unit_cost": req.unit_cost,
                "currency": currency,
            },
            optional_recommended_fields={"unit": unit, "selling_price": req.selling_price},
        )
        product = ProductModel(
            id=uuid4(),
            tenant_id=self._tenant_id,
            name=req.name.strip(),
            category=req.category,
            is_synthetic=req.is_synthetic,
        )
        self._session.add(product)
        await self._session.flush()

        material_id: UUID | None = None
        if req.material_name:
            existing_mat = (
                await self._session.execute(
                    select(MaterialModel).where(
                        MaterialModel.tenant_id == self._tenant_id,
                        MaterialModel.name == req.material_name.strip(),
                    )
                )
            ).scalar_one_or_none()
            if existing_mat is None:
                existing_mat = MaterialModel(
                    id=uuid4(),
                    tenant_id=self._tenant_id,
                    name=req.material_name.strip(),
                    category=req.category,
                    is_synthetic=req.is_synthetic,
                )
                self._session.add(existing_mat)
                await self._session.flush()
            material_id = existing_mat.id

        sku = SkuModel(
            id=uuid4(),
            tenant_id=self._tenant_id,
            product_id=product.id,
            material_id=material_id,
            sku_code=req.sku_code.strip(),
            unit=unit,
            unit_cost=req.unit_cost,
            currency=currency,
            selling_price=req.selling_price,
            data_quality_score=quality.score,
            missing_fields=list(quality.missing_fields),
            is_synthetic=req.is_synthetic,
        )
        self._session.add(sku)
        await self._session.flush()

        if req.supplier_id is not None:
            sup = await self._require_supplier(req.supplier_id)
            self._session.add(
                SupplierProductModel(
                    id=uuid4(),
                    tenant_id=self._tenant_id,
                    supplier_id=sup.id,
                    sku_id=sku.id,
                    is_primary=True,
                    is_synthetic=req.is_synthetic,
                )
            )
            await self._session.flush()
        return product, sku

    async def list_skus(self) -> list[tuple[SkuModel, ProductModel]]:
        stmt = (
            select(SkuModel, ProductModel)
            .join(ProductModel, ProductModel.id == SkuModel.product_id)
            .where(SkuModel.tenant_id == self._tenant_id)
            .order_by(SkuModel.sku_code.asc())
        )
        rows = (await self._session.execute(stmt)).all()
        return [(r[0], r[1]) for r in rows]

    async def create_purchase_order(
        self, req: PurchaseOrderCreateRequest
    ) -> tuple[PurchaseOrderModel, list[PurchaseOrderLineModel]]:
        await self._require_supplier(req.supplier_id)
        raw_lines = (
            list(req.lines)
            if req.lines is not None
            else [
                PurchaseOrderLineInput(
                    line_number=1,
                    sku_id=req.sku_id,
                    quantity=req.quantity,
                    unit_cost=req.unit_cost,
                    currency=req.currency,
                    expected_delivery_date=req.expected_delivery_date,
                )
            ]
        )
        assert raw_lines[0].sku_id is not None
        seen_line_numbers: set[int] = set()
        for idx, line in enumerate(raw_lines, start=1):
            await self._require_sku(line.sku_id)
            line_number = line.line_number if line.line_number is not None else idx
            if line_number in seen_line_numbers:
                raise ValueError("Duplicate purchase order line numbers.")
            seen_line_numbers.add(line_number)

        prepared: list[PurchaseOrderLineModel] = []
        all_totals_known = True
        combined_missing: set[str] = set()
        for idx, line in enumerate(raw_lines, start=1):
            line_currency = normalize_currency_code(line.currency)
            line_total = (
                (line.quantity * line.unit_cost).quantize(Decimal("0.0001"))
                if line.quantity is not None and line.unit_cost is not None
                else None
            )
            if line_total is None:
                all_totals_known = False
            quality = score_record_quality(
                required_fields={
                    "quantity": line.quantity,
                    "unit_cost": line.unit_cost,
                    "currency": line_currency,
                    "expected_delivery_date": line.expected_delivery_date,
                }
            )
            combined_missing.update(quality.missing_fields)
            prepared.append(
                PurchaseOrderLineModel(
                    id=uuid4(),
                    tenant_id=self._tenant_id,
                    line_number=line.line_number if line.line_number is not None else idx,
                    sku_id=line.sku_id,
                    quantity=line.quantity,
                    unit_cost=line.unit_cost,
                    currency=line_currency,
                    total_value=line_total,
                    expected_delivery_date=line.expected_delivery_date,
                    missing_fields=list(quality.missing_fields),
                    is_synthetic=req.is_synthetic,
                )
            )

        prepared.sort(key=lambda line: line.line_number)
        first = prepared[0]
        po = PurchaseOrderModel(
            id=uuid4(),
            tenant_id=self._tenant_id,
            po_number=req.po_number.strip(),
            supplier_id=req.supplier_id,
            sku_id=first.sku_id,
            quantity=first.quantity,
            unit_cost=first.unit_cost,
            currency=first.currency,
            total_value=(
                sum(
                    (ln.total_value for ln in prepared if ln.total_value is not None),
                    Decimal("0.0000"),
                )
                if all_totals_known
                else None
            ),
            expected_delivery_date=min(
                (
                    ln.expected_delivery_date
                    for ln in prepared
                    if ln.expected_delivery_date is not None
                ),
                default=None,
            ),
            status=req.status,
            missing_fields=sorted(combined_missing),
            is_synthetic=req.is_synthetic,
        )
        self._session.add(po)
        await self._session.flush()
        for prepared_line in prepared:
            prepared_line.purchase_order_id = po.id
            self._session.add(prepared_line)
        await self._session.flush()
        return po, prepared

    async def list_purchase_orders(self) -> list[PurchaseOrderModel]:
        stmt = (
            select(PurchaseOrderModel)
            .where(PurchaseOrderModel.tenant_id == self._tenant_id)
            .order_by(PurchaseOrderModel.created_at.desc())
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def list_purchase_order_lines(
        self, purchase_order_ids: list[UUID] | None = None
    ) -> list[PurchaseOrderLineModel]:
        stmt = select(PurchaseOrderLineModel).where(
            PurchaseOrderLineModel.tenant_id == self._tenant_id
        )
        if purchase_order_ids is not None:
            if not purchase_order_ids:
                return []
            stmt = stmt.where(PurchaseOrderLineModel.purchase_order_id.in_(purchase_order_ids))
        stmt = stmt.order_by(
            PurchaseOrderLineModel.purchase_order_id.asc(),
            PurchaseOrderLineModel.line_number.asc(),
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def list_purchase_orders_with_lines(
        self,
    ) -> list[tuple[PurchaseOrderModel, list[PurchaseOrderLineModel]]]:
        pos = await self.list_purchase_orders()
        lines = await self.list_purchase_order_lines([po.id for po in pos])
        grouped: dict[UUID, list[PurchaseOrderLineModel]] = {}
        for line in lines:
            grouped.setdefault(line.purchase_order_id, []).append(line)
        return [(po, grouped.get(po.id, [])) for po in pos]

    async def upsert_inventory(self, req: InventoryUpsertRequest) -> InventoryPositionModel:
        await self._require_sku(req.sku_id)
        quality = score_record_quality(
            required_fields={
                "on_hand_qty": req.on_hand_qty,
                "avg_daily_demand": req.avg_daily_demand,
            }
        )
        existing = (
            await self._session.execute(
                select(InventoryPositionModel).where(
                    InventoryPositionModel.tenant_id == self._tenant_id,
                    InventoryPositionModel.sku_id == req.sku_id,
                    InventoryPositionModel.location == req.location,
                )
            )
        ).scalar_one_or_none()
        if existing is None:
            existing = InventoryPositionModel(
                id=uuid4(),
                tenant_id=self._tenant_id,
                sku_id=req.sku_id,
                location=req.location,
                on_hand_qty=req.on_hand_qty,
                reserved_qty=req.reserved_qty,
                avg_daily_demand=req.avg_daily_demand,
                safety_stock_days=req.safety_stock_days,
                reorder_point=req.reorder_point,
                missing_fields=list(quality.missing_fields),
                is_synthetic=req.is_synthetic,
            )
            self._session.add(existing)
        else:
            existing.on_hand_qty = req.on_hand_qty
            existing.reserved_qty = req.reserved_qty
            existing.avg_daily_demand = req.avg_daily_demand
            existing.safety_stock_days = req.safety_stock_days
            existing.reorder_point = req.reorder_point
            existing.missing_fields = list(quality.missing_fields)
        await self._session.flush()
        return existing

    async def list_inventory(self) -> list[InventoryPositionModel]:
        stmt = select(InventoryPositionModel).where(
            InventoryPositionModel.tenant_id == self._tenant_id
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def create_shipment(self, req: ShipmentCreateRequest) -> ShipmentModel:
        po = (
            await self._session.execute(
                select(PurchaseOrderModel).where(
                    PurchaseOrderModel.id == req.purchase_order_id,
                    PurchaseOrderModel.tenant_id == self._tenant_id,
                )
            )
        ).scalar_one_or_none()
        if po is None:
            raise NotFoundError("Purchase order not found.")
        shipment = ShipmentModel(
            id=uuid4(),
            tenant_id=self._tenant_id,
            shipment_ref=req.shipment_ref.strip(),
            purchase_order_id=po.id,
            carrier=req.carrier,
            origin_port=req.origin_port.upper() if req.origin_port else None,
            dest_port=req.dest_port.upper() if req.dest_port else None,
            eta_date=req.eta_date,
            actual_delivery_date=req.actual_delivery_date,
            status=req.status,
            is_synthetic=req.is_synthetic,
        )
        self._session.add(shipment)
        await self._session.flush()
        return shipment

    async def list_shipments(self) -> list[ShipmentModel]:
        stmt = select(ShipmentModel).where(ShipmentModel.tenant_id == self._tenant_id)
        return list((await self._session.execute(stmt)).scalars().all())

    async def seed_synthetic_demo(self) -> SeedDemoResponse:
        """Populate tenant with repeatable, explicitly synthetic disruption demo records."""
        dataset = generate_disruption_demo_dataset()
        sup_map: dict[str, UUID] = {}
        existing_sups = await self.list_suppliers()
        for s in existing_sups:
            if s.external_code:
                sup_map[s.external_code] = s.id

        sup_created = 0
        for syn in dataset.suppliers:
            if syn.external_code in sup_map:
                continue
            model, _ = await self.create_supplier(
                SupplierCreateRequest(
                    external_code=syn.external_code,
                    name=syn.name,
                    country_code=syn.country_code,
                    criticality=syn.criticality,
                    substitutability=syn.substitutability,
                    on_time_rate=syn.on_time_rate,
                    avg_lead_time_days=syn.avg_lead_time_days,
                    site_name=syn.site_name,
                    region=syn.region,
                    port_code=syn.port_code,
                    source_type="synthetic",
                    source_record_id=syn.external_code,
                    is_synthetic=True,
                )
            )
            sup_map[syn.external_code] = model.id
            sup_created += 1

        existing_skus = {s.sku_code: s.id for s, _ in await self.list_skus()}
        skus_created = 0
        pos_created = 0
        inv_created = 0
        ship_created = 0
        for b in dataset.bundles:
            if b.sku_code in existing_skus:
                continue
            sup_id = sup_map[b.supplier_code]
            _, sku = await self.create_product_sku(
                ProductCreateRequest(
                    name=b.product_name,
                    category=b.category,
                    sku_code=b.sku_code,
                    unit=b.unit,
                    unit_cost=b.unit_cost,
                    currency=b.currency,
                    selling_price=(b.unit_cost * Decimal("1.45")).quantize(Decimal("0.01")),
                    supplier_id=sup_id,
                    material_name=b.material_name,
                    is_synthetic=True,
                )
            )
            skus_created += 1
            await self.upsert_inventory(
                InventoryUpsertRequest(
                    sku_id=sku.id,
                    location="US-WEST-DC",
                    on_hand_qty=b.on_hand_qty,
                    reserved_qty=Decimal("0"),
                    avg_daily_demand=b.avg_daily_demand,
                    safety_stock_days=b.safety_stock_days,
                    is_synthetic=True,
                )
            )
            inv_created += 1
            po, _ = await self.create_purchase_order(
                PurchaseOrderCreateRequest(
                    po_number=b.po_number,
                    supplier_id=sup_id,
                    sku_id=sku.id,
                    quantity=b.po_qty,
                    unit_cost=b.unit_cost,
                    currency=b.currency,
                    expected_delivery_date=dataset.reference_date
                    + timedelta(days=b.expected_delivery_days),
                    status="in_transit",
                    is_synthetic=True,
                )
            )
            pos_created += 1
            await self.create_shipment(
                ShipmentCreateRequest(
                    shipment_ref=b.shipment_ref,
                    purchase_order_id=po.id,
                    carrier=b.carrier,
                    origin_port=b.origin_port,
                    dest_port=b.dest_port,
                    eta_date=dataset.reference_date + timedelta(days=b.expected_delivery_days),
                    status="in_transit",
                    is_synthetic=True,
                )
            )
            ship_created += 1

        return SeedDemoResponse(
            scenario_name=dataset.scenario_name,
            is_synthetic=True,
            assumptions=list(dataset.assumptions),
            suppliers_created=sup_created,
            skus_created=skus_created,
            purchase_orders_created=pos_created,
            inventory_created=inv_created,
            shipments_created=ship_created,
        )

    async def _require_supplier(self, supplier_id: UUID) -> SupplierModel:
        sup = (
            await self._session.execute(
                select(SupplierModel).where(
                    SupplierModel.id == supplier_id,
                    SupplierModel.tenant_id == self._tenant_id,
                )
            )
        ).scalar_one_or_none()
        if sup is None:
            raise NotFoundError("Supplier not found.")
        return sup

    async def _require_sku(self, sku_id: UUID) -> SkuModel:
        sku = (
            await self._session.execute(
                select(SkuModel).where(
                    SkuModel.id == sku_id,
                    SkuModel.tenant_id == self._tenant_id,
                )
            )
        ).scalar_one_or_none()
        if sku is None:
            raise NotFoundError("SKU not found.")
        return sku
