"""Sandbox scenario API persistence, missing-input reporting, and reset tests."""

from __future__ import annotations

from httpx import ASGITransport, AsyncClient
from tests.unit.db_helpers import make_sqlite_test_db

from tradeshock_api.main import create_app
from tradeshock_contracts.config import AppSettings, Environment
from tradeshock_domain.sandbox import SANDBOX_FORMULA_VERSION


def _cfg() -> AppSettings:
    return AppSettings(
        environment=Environment.TEST,
        embedding_backend="hash",
        database_url="sqlite+aiosqlite:///:memory:",
        session_secret="test-secret-value-at-least-32-characters-long",  # type: ignore[arg-type]
        argon2_time_cost=1,
        argon2_memory_cost_kib=8192,
    )


async def _register(client: AsyncClient, slug: str) -> dict[str, str]:
    res = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": f"Tenant {slug}",
            "tenant_slug": slug,
            "email": f"{slug}@example.com",
            "display_name": "Sandbox Tester",
            "password": "StrongPassword!123",
        },
    )
    assert res.status_code == 201, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


async def _live_snapshot(client: AsyncClient, hdr: dict[str, str]) -> dict[str, object]:
    suppliers = (await client.get("/api/v1/suppliers", headers=hdr)).json()
    purchase_orders = (await client.get("/api/v1/purchase-orders", headers=hdr)).json()
    inventory = (await client.get("/api/v1/inventory", headers=hdr)).json()
    return {"suppliers": suppliers, "purchase_orders": purchase_orders, "inventory": inventory}


async def test_sandbox_scenario_run_persists_and_does_not_mutate_live_data() -> None:
    db = await make_sqlite_test_db()
    try:
        app = create_app(settings=_cfg(), db_handle=db)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            hdr = await _register(client, "sandbox-tenant")

            seed = await client.post("/api/v1/imports/seed-synthetic-demo", headers=hdr)
            assert seed.status_code == 201, seed.text
            before = await _live_snapshot(client, hdr)

            payload = {
                "name": "Procurement sandbox",
                "delay_days": 14,
                "partial_fulfilment_ratio": 0.5,
            }
            run1 = await client.post("/api/v1/sandbox/scenarios", headers=hdr, json=payload)
            assert run1.status_code == 201, run1.text
            body = run1.json()
            assert body["formula_version"] == SANDBOX_FORMULA_VERSION
            assert body["inputs_snapshot"]["mode"] == "procurement_sandbox"
            assert body["inputs_snapshot"]["delay_days"] == 14
            assert body["inputs_snapshot"]["environment_source"] == "seeded"
            assert body["inputs_snapshot"]["partial_fulfilment_ratio"] == "0.5"
            assert body["inputs_snapshot"]["sku_count"] == 3
            assert body["missing_inputs"] == []
            assert body["outputs_snapshot"]["formula_version"] == SANDBOX_FORMULA_VERSION
            assert len(body["outputs_snapshot"]["per_sku"]) == 3
            assert body["outputs_snapshot"]["aggregate"]["missing_inputs"] == []
            assert body["outputs_snapshot"]["aggregate"]["total_unmet_units"] is not None

            run2 = await client.post("/api/v1/sandbox/scenarios", headers=hdr, json=payload)
            assert run2.status_code == 201, run2.text
            assert run2.json()["outputs_snapshot"] == body["outputs_snapshot"]

            listed = (await client.get("/api/v1/sandbox/scenarios", headers=hdr)).json()
            assert len(listed) == 2

            hdr_b = await _register(client, "sandbox-tenant-b")
            listed_b = (await client.get("/api/v1/sandbox/scenarios", headers=hdr_b)).json()
            assert listed_b == []

            after = await _live_snapshot(client, hdr)
            assert after == before

            reset_no_clear = await client.post(
                "/api/v1/sandbox/reset", headers=hdr, json={"clear_runs": False}
            )
            assert reset_no_clear.status_code == 200, reset_no_clear.text
            assert reset_no_clear.json()["cleared_runs"] == 0
            still_listed = (await client.get("/api/v1/sandbox/scenarios", headers=hdr)).json()
            assert len(still_listed) == 2

            reset = await client.post(
                "/api/v1/sandbox/reset", headers=hdr, json={"clear_runs": True}
            )
            assert reset.status_code == 200, reset.text
            reset_body = reset.json()
            assert reset_body["cleared_runs"] == 2
            assert reset_body["seed"] == 20261225
            assert reset_body["formula_version"] == SANDBOX_FORMULA_VERSION
            assert len(reset_body["sku_inputs"]) == 3
            listed_after_reset = (await client.get("/api/v1/sandbox/scenarios", headers=hdr)).json()
            assert listed_after_reset == []
    finally:
        await db.dispose()


async def test_sandbox_scenario_custom_missing_inputs_are_reported() -> None:
    db = await make_sqlite_test_db()
    try:
        app = create_app(settings=_cfg(), db_handle=db)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            hdr = await _register(client, "sandbox-sparse")
            payload = {"name": "Sparse sandbox", "sku_inputs": [{"sku_code": "SKU-SPARSE"}]}
            res = await client.post("/api/v1/sandbox/scenarios", headers=hdr, json=payload)
            assert res.status_code == 201, res.text
            body = res.json()
            assert body["inputs_snapshot"]["environment_source"] == "custom"
            assert body["inputs_snapshot"]["sku_count"] == 1
            assert len(body["outputs_snapshot"]["per_sku"]) == 1
            per_sku = body["outputs_snapshot"]["per_sku"][0]
            assert per_sku["coverage_days"] is None
            assert per_sku["stockout_days"] is None
            assert per_sku["unmet_units"] is None
            assert per_sku["emergency_procurement_cost"] is None
            assert set(per_sku["missing_inputs"]) == {
                "available_inventory",
                "avg_daily_demand",
                "open_po_qty",
                "unit_cost",
                "selling_price",
                "currency",
            }
            assert set(body["missing_inputs"]) == set(per_sku["missing_inputs"])
            assert body["outputs_snapshot"]["aggregate"]["total_unmet_units"] is None
            assert body["outputs_snapshot"]["aggregate"]["total_stockout_days"] is None
            assert body["outputs_snapshot"]["aggregate"]["currency_totals"] == {}
    finally:
        await db.dispose()
