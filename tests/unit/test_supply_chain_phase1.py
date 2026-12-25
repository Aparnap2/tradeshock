"""Unit & API tests for Phase 1 supply-chain domain, import, dedup, and isolation."""

from __future__ import annotations

from decimal import Decimal

import pytest
from httpx import ASGITransport, AsyncClient
from tests.unit.db_helpers import make_sqlite_test_db

from tradeshock_api.main import create_app
from tradeshock_contracts.config import AppSettings, Environment
from tradeshock_database.supply_chain_models import (
    ImportBatchModel,  # noqa: F401
    InventoryPositionModel,  # noqa: F401
    MaterialModel,  # noqa: F401
    ProductModel,  # noqa: F401
    PurchaseOrderModel,  # noqa: F401
    RecordVersionModel,  # noqa: F401
    ShipmentModel,  # noqa: F401
    SkuModel,  # noqa: F401
    SupplierModel,  # noqa: F401
    SupplierProductModel,  # noqa: F401
    SupplierSiteModel,  # noqa: F401
)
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


def test_normalization_and_missing_data_policy() -> None:
    assert normalize_supplier_name("Apex Electronics Co., Ltd.") == "apex electronics"
    assert normalize_country_code(" tw ") == "TW"
    assert normalize_country_code("invalid") is None
    assert normalize_currency_code("usd") == "USD"
    assert normalize_currency_code(None) is None  # never silently default to USD
    assert normalize_unit("pcs") == "unit"
    assert normalize_unit(None) is None


def test_supplier_entity_resolution_exact_and_fuzzy() -> None:
    cands = [
        SupplierMatchCandidate(
            supplier_id="sup-1",
            external_code="SUP-001",
            normalized_name="pacific precision components",
            country_code="TW",
        )
    ]
    exact = resolve_supplier_match(
        name="Different", external_code="sup-001", country_code="US", candidates=cands
    )
    assert exact.matched_supplier_id == "sup-1"
    assert exact.confidence == Decimal("1.00")

    norm = resolve_supplier_match(
        name="Pacific Precision Components Ltd.",
        external_code=None,
        country_code="TW",
        candidates=cands,
    )
    assert norm.matched_supplier_id == "sup-1"
    assert norm.confidence == Decimal("0.95")

    fuzzy = resolve_supplier_match(
        name="Pacific Precision Modules",
        external_code=None,
        country_code="TW",
        candidates=cands,
    )
    assert fuzzy.is_ambiguous is True


def test_data_quality_scoring_flags_missing_fields() -> None:
    qa = score_record_quality(
        required_fields={"name": "Acme", "country_code": None},
        optional_recommended_fields={"external_code": "X1", "on_time_rate": None},
    )
    assert qa.score == Decimal("0.50")
    assert qa.missing_fields == ("country_code",)
    assert "missing_recommended:on_time_rate" in qa.warnings


def test_synthetic_generator_repeatable_and_labelled() -> None:
    d1 = generate_disruption_demo_dataset()
    d2 = generate_disruption_demo_dataset()
    assert d1 == d2
    assert d1.is_synthetic is True
    assert len(d1.suppliers) == 3
    assert len(d1.bundles) == 3


_make_db = make_sqlite_test_db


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
async def test_phase1_import_dedup_seed_and_tenant_isolation() -> None:
    db = await _make_db()
    try:
        app = create_app(settings=_cfg(), db_handle=db)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            reg_a = await client.post(
                "/api/v1/auth/register",
                json={
                    "tenant_name": "Alpha Dist",
                    "tenant_slug": "alpha-dist",
                    "email": "alpha@example.com",
                    "display_name": "Alpha",
                    "password": "StrongPassword!123",
                },
            )
            tok_a = reg_a.json()["access_token"]
            hdr_a = {"Authorization": f"Bearer {tok_a}"}

            seed = await client.post("/api/v1/imports/seed-synthetic-demo", headers=hdr_a)
            assert seed.status_code == 201
            assert seed.json()["is_synthetic"] is True
            assert seed.json()["suppliers_created"] == 3

            # Import CSV containing a duplicate supplier + one invalid row.
            csv_payload = (
                "name,country_code,external_code,criticality\n"
                "Pacific Precision Components Ltd.,TW,SUP-TW-001,critical\n"
                ",US,BAD-ROW,invalid_tier\n"
            )
            imp = await client.post(
                "/api/v1/imports/suppliers",
                headers=hdr_a,
                json={
                    "format": "csv",
                    "payload": csv_payload,
                    "source_name": "test.csv",
                    "is_synthetic": True,
                },
            )
            assert imp.status_code == 201
            body = imp.json()
            assert body["total_rows"] == 2
            assert body["accepted_rows"] == 1
            assert body["duplicate_rows"] == 1
            assert body["error_rows"] == 1

            # Register tenant B and verify isolation.
            reg_b = await client.post(
                "/api/v1/auth/register",
                json={
                    "tenant_name": "Beta Dist",
                    "tenant_slug": "beta-dist",
                    "email": "beta@example.com",
                    "display_name": "Beta",
                    "password": "StrongPassword!123",
                },
            )
            hdr_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}
            sups_b = await client.get("/api/v1/suppliers", headers=hdr_b)
            assert sups_b.status_code == 200
            assert sups_b.json() == []
            assert len((await client.get("/api/v1/purchase-orders", headers=hdr_a)).json()) == 3
            assert len((await client.get("/api/v1/inventory", headers=hdr_a)).json()) == 3
            assert len((await client.get("/api/v1/shipments", headers=hdr_a)).json()) == 3
    finally:
        await db.dispose()
