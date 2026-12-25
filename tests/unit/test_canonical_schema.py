"""Supplier Disruption MVP canonical business-context schema tests."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from tests.unit.db_helpers import make_sqlite_test_db

from tradeshock_api.main import create_app
from tradeshock_contracts.config import AppSettings, Environment
from tradeshock_contracts.supply_chain import (
    InventoryUpsertRequest,
    PurchaseOrderCreateRequest,
    PurchaseOrderLineInput,
    ShipmentCreateRequest,
)


def test_po_contract_requires_lines_or_legacy_and_rejects_ambiguous_input() -> None:
    sku = uuid4()
    supplier = uuid4()
    legacy = PurchaseOrderCreateRequest(
        po_number="PO-1", supplier_id=supplier, sku_id=sku, quantity=Decimal("5")
    )
    assert legacy.lines is None
    assert legacy.sku_id == sku

    with pytest.raises(ValidationError):
        PurchaseOrderCreateRequest(po_number="PO-2", supplier_id=supplier)

    with pytest.raises(ValidationError):
        PurchaseOrderCreateRequest(
            po_number="PO-3",
            supplier_id=supplier,
            sku_id=sku,
            lines=[PurchaseOrderLineInput(sku_id=sku, quantity=Decimal("1"))],
        )

    with pytest.raises(ValidationError):
        PurchaseOrderCreateRequest(
            po_number="PO-4",
            supplier_id=supplier,
            lines=[
                PurchaseOrderLineInput(line_number=1, sku_id=sku),
                PurchaseOrderLineInput(line_number=1, sku_id=sku),
            ],
        )

    with pytest.raises(ValidationError):
        PurchaseOrderCreateRequest(
            po_number="PO-5",
            supplier_id=supplier,
            lines=[
                PurchaseOrderLineInput(line_number=1, sku_id=sku),
                PurchaseOrderLineInput(sku_id=sku),
            ],
        )


def test_inventory_and_shipment_contracts_preserve_explicit_optional_fields() -> None:
    sku = uuid4()
    inv = InventoryUpsertRequest(sku_id=sku, reorder_point=Decimal("25"))
    assert inv.reorder_point == Decimal("25")
    ship = ShipmentCreateRequest(
        shipment_ref="SHP-1",
        purchase_order_id=uuid4(),
        actual_delivery_date=date(2026, 12, 20),
    )
    assert ship.actual_delivery_date == date(2026, 12, 20)


def _cfg() -> AppSettings:
    return AppSettings(
        environment=Environment.TEST,
        embedding_backend="hash",
        database_url="sqlite+aiosqlite:///:memory:",
        session_secret="test-secret-value-at-least-32-characters-long",  # type: ignore[arg-type]
        argon2_time_cost=1,
        argon2_memory_cost_kib=8192,
    )


@pytest.mark.integration
async def test_canonical_lines_api_exposure_and_missing_values() -> None:
    db = await make_sqlite_test_db()
    try:
        app = create_app(settings=_cfg(), db_handle=db)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            reg = await client.post(
                "/api/v1/auth/register",
                json={
                    "tenant_name": "Canonical Importer",
                    "tenant_slug": "canonical-importer",
                    "email": "canon@example.com",
                    "display_name": "Canon",
                    "password": "StrongPassword!123",
                },
            )
            assert reg.status_code == 201, reg.text
            hdr = {"Authorization": f"Bearer {reg.json()['access_token']}"}

            sup_resp = await client.post(
                "/api/v1/suppliers",
                headers=hdr,
                json={
                    "external_code": "SUP-TW-9",
                    "name": "Canonical Taiwan Components",
                    "country_code": "TW",
                    "criticality": "critical",
                    "substitutability": "single_source",
                    "site_name": "Kaohsiung Plant",
                    "region": "Southern Taiwan",
                    "port_code": "TWKHH",
                },
            )
            assert sup_resp.status_code == 201, sup_resp.text
            sup_id = sup_resp.json()["id"]

            sku_ids: list[str] = []
            for code, cost in (("SKU-A", "20"), ("SKU-B", "10")):
                sku_resp = await client.post(
                    "/api/v1/skus",
                    headers=hdr,
                    json={
                        "name": f"Product {code}",
                        "sku_code": code,
                        "unit": "unit",
                        "unit_cost": cost,
                        "currency": "USD",
                        "selling_price": "30",
                        "supplier_id": sup_id,
                    },
                )
                assert sku_resp.status_code == 201, sku_resp.text
                sku_ids.append(sku_resp.json()["id"])

            po_resp = await client.post(
                "/api/v1/purchase-orders",
                headers=hdr,
                json={
                    "po_number": "PO-MULTI-1",
                    "supplier_id": sup_id,
                    "status": "in_transit",
                    "lines": [
                        {
                            "line_number": 2,
                            "sku_id": sku_ids[1],
                            "quantity": "50",
                            "unit_cost": "10",
                            "currency": "usd",
                            "expected_delivery_date": "2026-12-22",
                        },
                        {
                            "line_number": 1,
                            "sku_id": sku_ids[0],
                            "quantity": "100",
                            "unit_cost": "20",
                            "currency": "USD",
                            "expected_delivery_date": "2026-12-18",
                        },
                    ],
                },
            )
            assert po_resp.status_code == 201, po_resp.text
            po = po_resp.json()
            assert [ln["line_number"] for ln in po["lines"]] == [1, 2]
            assert po["sku_id"] == sku_ids[0]
            assert Decimal(po["total_value"]) == Decimal("2500.0000")
            assert po["expected_delivery_date"] == "2026-12-18"
            assert po["lines"][1]["currency"] == "USD"
            assert po["missing_fields"] == []

            listed = await client.get("/api/v1/purchase-orders", headers=hdr)
            assert listed.status_code == 200
            assert len(listed.json()[0]["lines"]) == 2

            # Partial line data stays explicit as missing, never defaulted.
            po_missing = await client.post(
                "/api/v1/purchase-orders",
                headers=hdr,
                json={
                    "po_number": "PO-MISSING-1",
                    "supplier_id": sup_id,
                    "lines": [{"sku_id": sku_ids[0], "quantity": "5"}],
                },
            )
            assert po_missing.status_code == 201, po_missing.text
            miss = po_missing.json()
            assert miss["total_value"] is None
            assert miss["lines"][0]["total_value"] is None
            assert set(miss["lines"][0]["missing_fields"]) == {
                "unit_cost",
                "currency",
                "expected_delivery_date",
            }

            inv_resp = await client.post(
                "/api/v1/inventory",
                headers=hdr,
                json={
                    "sku_id": sku_ids[0],
                    "location": "US-WEST-DC",
                    "on_hand_qty": "100",
                    "reserved_qty": "10",
                    "avg_daily_demand": "10",
                    "safety_stock_days": "7",
                    "reorder_point": "40",
                },
            )
            assert inv_resp.status_code == 200, inv_resp.text
            assert Decimal(inv_resp.json()["reorder_point"]) == Decimal("40.00")

            ship_resp = await client.post(
                "/api/v1/shipments",
                headers=hdr,
                json={
                    "shipment_ref": "SHP-MULTI-1",
                    "purchase_order_id": po["id"],
                    "eta_date": "2026-12-18",
                    "actual_delivery_date": "2026-12-19",
                    "status": "delivered",
                },
            )
            assert ship_resp.status_code == 201, ship_resp.text
            assert ship_resp.json()["actual_delivery_date"] == "2026-12-19"

            ev_resp = await client.post(
                "/api/v1/events/ingest",
                headers=hdr,
                json={
                    "title": "Kaohsiung port closure hits TWKHH",
                    "body": "Port closure in Taiwan affects supplier shipments at TWKHH.",
                    "category": "logistics",
                    "severity": "high",
                    "is_synthetic": True,
                },
            )
            assert ev_resp.status_code == 201, ev_resp.text
            event_id = ev_resp.json()["id"]
            exposure = await client.get(f"/api/v1/exposure/events/{event_id}", headers=hdr)
            assert exposure.status_code == 200, exposure.text
            body = exposure.json()
            assert body["affected_sku_codes"] == ["SKU-A", "SKU-B"]
            assert Decimal(body["affected_po_value"]) == Decimal("2500.00")
            assert body["affected_po_count"] == 2  # includes the missing-line PO
    finally:
        await db.dispose()
