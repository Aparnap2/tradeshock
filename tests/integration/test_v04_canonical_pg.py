"""v0.4 PostgreSQL integration: canonical schema migration and business RLS."""

from __future__ import annotations

import os
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import text

from tradeshock_contracts.config import AppSettings, Environment
from tradeshock_database.models import TenantModel
from tradeshock_database.session import create_database_handle
from tradeshock_database.supply_chain_models import (
    ProductModel,
    PurchaseOrderLineModel,
    PurchaseOrderModel,
    ShipmentModel,
    SkuModel,
    SupplierModel,
    SupplierSiteModel,
)

PG_URL = os.getenv("TEST_POSTGRES_URL")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not PG_URL, reason="TEST_POSTGRES_URL not set"),
]

_RLS_TABLES = (
    "supplier_sites",
    "products",
    "materials",
    "skus",
    "supplier_products",
    "shipments",
    "purchase_order_lines",
    "import_batches",
    "record_versions",
)


async def test_pg_canonical_schema_columns_policies_and_rls() -> None:
    assert PG_URL is not None
    cfg = AppSettings(
        _env_file=None,  # type: ignore[call-arg]
        environment=Environment.TEST,
        database_url=PG_URL,
        session_secret="pg-v04-schema-secret-minimum-32-characters-000000",
    )
    db = create_database_handle(cfg.async_database_url, connect_timeout_seconds=5.0)
    role_name = f"ts_v04_rls_{uuid4().hex[:8]}"
    try:
        async with db.session_factory() as session:
            # New columns and table exist from migration 0008.
            columns = (
                await session.execute(
                    text(
                        "SELECT table_name, column_name FROM information_schema.columns "
                        "WHERE table_schema = 'business' "
                        "AND ((table_name = 'inventory_positions' "
                        "AND column_name = 'reorder_point') "
                        "OR (table_name = 'shipments' "
                        "AND column_name = 'actual_delivery_date') "
                        "OR (table_name = 'purchase_order_lines' "
                        "AND column_name IN ('line_number', 'sku_id', 'total_value')))"
                    )
                )
            ).all()
            assert len(columns) == 5

            lifecycle_columns = (
                (
                    await session.execute(
                        text(
                            "SELECT column_name FROM information_schema.columns "
                            "WHERE table_schema = 'investigations' "
                            "AND table_name = 'investigations' "
                            "AND column_name IN ('lifecycle_phase', 'lifecycle_reason')"
                        )
                    )
                )
                .scalars()
                .all()
            )
            assert sorted(lifecycle_columns) == ["lifecycle_phase", "lifecycle_reason"]
            lifecycle_constraint = (
                await session.execute(
                    text(
                        "SELECT 1 FROM pg_constraint c "
                        "JOIN pg_class t ON t.oid = c.conrelid "
                        "JOIN pg_namespace n ON n.oid = t.relnamespace "
                        "WHERE n.nspname = 'investigations' "
                        "AND t.relname = 'investigations' "
                        "AND c.conname = 'ck_investigations_lifecycle_phase'"
                    )
                )
            ).scalar_one_or_none()
            assert lifecycle_constraint == 1
            unique_constraint = (
                await session.execute(
                    text(
                        "SELECT 1 FROM pg_constraint c "
                        "JOIN pg_class t ON t.oid = c.conrelid "
                        "JOIN pg_namespace n ON n.oid = t.relnamespace "
                        "WHERE n.nspname = 'investigations' "
                        "AND t.relname = 'investigations' "
                        "AND c.conname = 'uq_investigations_tenant_event' "
                        "AND c.contype = 'u'"
                    )
                )
            ).scalar_one_or_none()
            assert unique_constraint == 1

            # Every canonical business table has RLS enabled with a tenant policy.
            rows = (
                await session.execute(
                    text(
                        "SELECT c.relname, c.relrowsecurity, p.policyname "
                        "FROM pg_class c "
                        "JOIN pg_namespace n ON n.oid = c.relnamespace "
                        "LEFT JOIN pg_policies p "
                        "ON p.schemaname = 'business' AND p.tablename = c.relname "
                        "WHERE n.nspname = 'business' AND c.relkind = 'r' "
                        "AND c.relname = ANY(:tables)"
                    ),
                    {"tables": list(_RLS_TABLES)},
                )
            ).all()
            by_table = {r[0]: (bool(r[1]), r[2]) for r in rows}
            for table in _RLS_TABLES:
                enabled, policy = by_table[table]
                assert enabled is True, table
                assert policy == f"tenant_isolation_business_{table}"

            t_a = TenantModel(id=uuid4(), name="V04 A", slug=f"v04-a-{uuid4().hex[:6]}")
            t_b = TenantModel(id=uuid4(), name="V04 B", slug=f"v04-b-{uuid4().hex[:6]}")
            session.add_all([t_a, t_b])
            await session.flush()

            def supplier(tenant_id, code: str) -> SupplierModel:
                return SupplierModel(
                    id=uuid4(),
                    tenant_id=tenant_id,
                    external_code=code,
                    name=f"Supplier {code}",
                    normalized_name=f"supplier {code}".lower(),
                    country_code="TW",
                    criticality="high",
                    substitutability="single_source",
                    data_quality_score=Decimal("80.00"),
                    missing_fields=[],
                    source_type="test",
                    content_hash="a" * 64,
                    is_synthetic=True,
                )

            def build_for(tenant_id, tag: str) -> dict[str, object]:
                sup = supplier(tenant_id, f"SUP-{tag}")
                product = ProductModel(
                    id=uuid4(), tenant_id=tenant_id, name=f"Product {tag}", is_synthetic=True
                )
                sku = SkuModel(
                    id=uuid4(),
                    tenant_id=tenant_id,
                    product_id=product.id,
                    sku_code=f"SKU-{tag}",
                    data_quality_score=Decimal("75.00"),
                    missing_fields=[],
                    is_synthetic=True,
                )
                po = PurchaseOrderModel(
                    id=uuid4(),
                    tenant_id=tenant_id,
                    po_number=f"PO-{tag}",
                    supplier_id=sup.id,
                    sku_id=sku.id,
                    quantity=Decimal("10"),
                    unit_cost=Decimal("5"),
                    currency="USD",
                    total_value=Decimal("50"),
                    status="open",
                    missing_fields=[],
                    is_synthetic=True,
                )
                line = PurchaseOrderLineModel(
                    id=uuid4(),
                    tenant_id=tenant_id,
                    purchase_order_id=po.id,
                    line_number=1,
                    sku_id=sku.id,
                    quantity=Decimal("10"),
                    unit_cost=Decimal("5"),
                    currency="USD",
                    total_value=Decimal("50"),
                    missing_fields=[],
                    is_synthetic=True,
                )
                shipment = ShipmentModel(
                    id=uuid4(),
                    tenant_id=tenant_id,
                    shipment_ref=f"SHP-{tag}",
                    purchase_order_id=po.id,
                    status="in_transit",
                    is_synthetic=True,
                )
                site = SupplierSiteModel(
                    id=uuid4(),
                    tenant_id=tenant_id,
                    supplier_id=sup.id,
                    site_name=f"Site {tag}",
                    is_synthetic=True,
                )
                return {
                    "supplier": sup,
                    "product": product,
                    "sku": sku,
                    "po": po,
                    "line": line,
                    "shipment": shipment,
                    "site": site,
                }

            async def persist_parts(parts: dict[str, object]) -> None:
                for key in ("supplier", "product", "sku", "po", "line", "shipment", "site"):
                    session.add(parts[key])
                    await session.flush()

            parts_a = build_for(t_a.id, "A")
            parts_b = build_for(t_b.id, "B")
            await persist_parts(parts_a)
            await persist_parts(parts_b)
            line_a = parts_a["line"]
            ship_a = parts_a["shipment"]
            line_b = parts_b["line"]
            ship_b = parts_b["shipment"]
            assert isinstance(line_a, PurchaseOrderLineModel)
            assert isinstance(line_b, PurchaseOrderLineModel)
            assert isinstance(ship_a, ShipmentModel)
            assert isinstance(ship_b, ShipmentModel)

            # Persisted canonical rows are visible to their owning tenant only.
            line_ids = (
                (
                    await session.execute(
                        text(
                            "SELECT id FROM business.purchase_order_lines "
                            "WHERE id IN (CAST(:a AS uuid), CAST(:b AS uuid))"
                        ),
                        {"a": str(line_a.id), "b": str(line_b.id)},
                    )
                )
                .scalars()
                .all()
            )
            assert len(line_ids) == 2

            await session.execute(text(f"CREATE ROLE {role_name} NOLOGIN NOSUPERUSER NOBYPASSRLS"))
            await session.execute(text(f"GRANT USAGE ON SCHEMA business TO {role_name}"))
            await session.execute(
                text(
                    f"GRANT SELECT ON business.purchase_order_lines, business.shipments, "
                    f"business.supplier_sites, business.products, business.skus, "
                    f"business.materials, business.supplier_products, "
                    f"business.import_batches, business.record_versions TO {role_name}"
                )
            )
            await session.commit()

            # Fail-closed: no tenant context yields zero rows for the non-owner role.
            await session.execute(text(f"SET LOCAL ROLE {role_name}"))
            none_count = (
                await session.execute(
                    text(
                        "SELECT COUNT(*) FROM business.purchase_order_lines "
                        "WHERE id IN (CAST(:a AS uuid), CAST(:b AS uuid))"
                    ),
                    {"a": str(line_a.id), "b": str(line_b.id)},
                )
            ).scalar_one()
            assert int(none_count) == 0

            await session.execute(
                text("SELECT set_config('app.current_tenant_id', :tid, true)"),
                {"tid": str(t_a.id)},
            )
            visible_lines = (
                await session.execute(
                    text(
                        "SELECT purchase_order_id FROM business.purchase_order_lines "
                        "WHERE id IN (CAST(:a AS uuid), CAST(:b AS uuid))"
                    ),
                    {"a": str(line_a.id), "b": str(line_b.id)},
                )
            ).all()
            assert len(visible_lines) == 1
            visible_ships = (
                await session.execute(
                    text(
                        "SELECT shipment_ref FROM business.shipments "
                        "WHERE id IN (CAST(:a AS uuid), CAST(:b AS uuid))"
                    ),
                    {"a": str(ship_a.id), "b": str(ship_b.id)},
                )
            ).all()
            assert [r[0] for r in visible_ships] == ["SHP-A"]
            await session.rollback()
    finally:
        async with db.session_factory() as cleanup:
            exists = (
                await cleanup.execute(
                    text("SELECT 1 FROM pg_roles WHERE rolname = :role"), {"role": role_name}
                )
            ).scalar_one_or_none()
            if exists:
                await cleanup.execute(
                    text(
                        f"REVOKE ALL PRIVILEGES ON business.purchase_order_lines, "
                        f"business.shipments, business.supplier_sites, business.products, "
                        f"business.skus, business.materials, business.supplier_products, "
                        f"business.import_batches, business.record_versions FROM {role_name}"
                    )
                )
                await cleanup.execute(
                    text(f"REVOKE ALL PRIVILEGES ON SCHEMA business FROM {role_name}")
                )
                await cleanup.execute(text(f"DROP ROLE IF EXISTS {role_name}"))
                await cleanup.commit()
        await db.dispose()
