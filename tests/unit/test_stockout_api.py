"""Stockout model registration, promotion gate, and prediction API tests."""

from __future__ import annotations

import copy
from uuid import UUID, uuid4

from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from tests.unit.db_helpers import make_sqlite_test_db

from tradeshock_api.main import create_app
from tradeshock_api.services_stockout import STOCKOUT_MODEL_NAME
from tradeshock_contracts.config import AppSettings, Environment
from tradeshock_database.lifecycle_models import MLModelVersionModel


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
            "display_name": "Stockout Tester",
            "password": "StrongPassword!123",
        },
    )
    assert res.status_code == 201, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _high_risk_payload() -> dict[str, object]:
    return {
        "sku_id": "SKU-SCARCE-001",
        "available_qty": 20.0,
        "avg_daily_demand": 10.0,
        "open_po_qty": 0.0,
        "safety_stock_days": 7.0,
        "reorder_point": 40.0,
        "supplier_lead_time_days": 30.0,
        "supplier_on_time_rate": 0.72,
        "supplier_delay_count": 4,
        "supplier_shipment_count": 10,
        "supplier_concentration": 0.9,
        "active_disruption": True,
        "disruption_severity": "critical",
        "supplier_substitutable": False,
        "reference_date": "2026-12-25",
    }


def _low_risk_payload() -> dict[str, object]:
    return {
        "sku_id": "SKU-PLENTIFUL-001",
        "available_qty": 600.0,
        "avg_daily_demand": 10.0,
        "open_po_qty": 0.0,
        "safety_stock_days": 10.0,
        "reorder_point": 100.0,
        "supplier_lead_time_days": 10.0,
        "supplier_on_time_rate": 1.0,
        "supplier_delay_count": 0,
        "supplier_shipment_count": 20,
        "supplier_concentration": 0.2,
        "active_disruption": False,
        "disruption_severity": "none",
        "supplier_substitutable": True,
        "reference_date": "2026-12-25",
    }


def _assert_monotonic(body: dict[str, object]) -> None:
    p7 = float(body["horizon_7d_probability"])  # type: ignore[arg-type]
    p14 = float(body["horizon_14d_probability"])  # type: ignore[arg-type]
    p30 = float(body["horizon_30d_probability"])  # type: ignore[arg-type]
    assert 0.0 <= p7 <= p14 <= p30 <= 1.0
    assert body["horizon_7d_risk"] in {"low", "medium", "high", "critical"}
    assert body["horizon_14d_risk"] in {"low", "medium", "high", "critical"}
    assert body["horizon_30d_risk"] in {"low", "medium", "high", "critical"}
    contributions = body["feature_contributions"]
    assert isinstance(contributions, dict)
    assert set(contributions) == {"7d", "14d", "30d"}
    for entries in contributions.values():
        assert isinstance(entries, list) and entries
        assert all({"feature", "contribution", "value"} <= set(entry) for entry in entries)


async def test_stockout_predict_falls_back_without_promoted_model() -> None:
    db = await make_sqlite_test_db()
    try:
        app = create_app(settings=_cfg(), db_handle=db)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            hdr = await _register(client, "stockout-fallback")

            response = await client.post(
                "/api/v1/ml/stockout/predict",
                headers=hdr,
                json=_high_risk_payload(),
            )
            assert response.status_code == 200, response.text
            body = response.json()
            assert body["sku_id"] == "SKU-SCARCE-001"
            assert body["model_version_id"] is None
            assert body["model_name"] == "coverage-rule-fallback"
            assert body["model_version"] == "fallback-v1"
            assert body["prediction_mode"] == "rule_based_fallback"
            assert body["validation_scope"] == "unvalidated_fallback"
            assert body["missing_inputs"] == []
            assert body["data_quality_score"] == 1.0
            assert body["confidence"] in {"low", "medium"}
            assert body["limitations"]
            _assert_monotonic(body)
            assert any(
                entry["feature"] == "coverage_gap" for entry in body["feature_contributions"]["30d"]
            )

            # Missing inputs are reported explicitly rather than defaulted.
            missing = await client.post(
                "/api/v1/ml/stockout/predict",
                headers=hdr,
                json={"sku_id": "SKU-MISSING"},
            )
            assert missing.status_code == 200, missing.text
            missing_body = missing.json()
            assert missing_body["missing_inputs"]
            assert {"available_qty", "avg_daily_demand", "supplier_substitutable"} <= set(
                missing_body["missing_inputs"]
            )
            assert missing_body["confidence"] == "low"
            assert float(missing_body["data_quality_score"]) < 0.5
            _assert_monotonic(missing_body)

            # Unknown explicit model id fails cleanly; invalid ranges fail validation.
            unknown = await client.post(
                "/api/v1/ml/stockout/predict",
                headers=hdr,
                json={**_high_risk_payload(), "model_id": str(uuid4())},
            )
            assert unknown.status_code == 404
            invalid = await client.post(
                "/api/v1/ml/stockout/predict",
                headers=hdr,
                json={**_high_risk_payload(), "avg_daily_demand": -1.0},
            )
            assert invalid.status_code == 422

            audit_rows = (await client.get("/api/v1/audit", headers=hdr)).json()
            event_types = {row["event_type"] for row in audit_rows}
            assert "ml.stockout_prediction_created" in event_types
    finally:
        await db.dispose()


async def test_stockout_evaluate_promote_predict_with_explanations() -> None:
    db = await make_sqlite_test_db()
    try:
        app = create_app(settings=_cfg(), db_handle=db)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            hdr_a = await _register(client, "stockout-a")
            hdr_b = await _register(client, "stockout-b")

            evaluated = await client.post("/api/v1/ml/stockout/evaluate", headers=hdr_a)
            assert evaluated.status_code == 201, evaluated.text
            candidate = evaluated.json()
            candidate_id = candidate["id"]
            assert candidate["model_name"] == STOCKOUT_MODEL_NAME
            assert candidate["status"] == "candidate"
            assert candidate["validation_scope"] == "synthetic_validation_only"
            assert candidate["algorithm"] == "logistic_regression_l2_pure_python"
            assert candidate["dataset_version"] == "synthetic-stockout-v1"
            assert candidate["promoted_at"] is None
            assert candidate["limitations"]
            metrics = candidate["metrics"]
            assert metrics["split_sizes"] == {"train": 360, "validation": 120, "test": 120}
            assert metrics["promotion_gate"]["owner_approved"] is False
            assert metrics["promotion_gate"]["passed"] is False
            assert "explicit_owner_approval_required" in metrics["promotion_gate"]["reasons"]
            assert set(metrics["model_parameters"]["weights_by_horizon"]) == {
                "7d",
                "14d",
                "30d",
            }

            listed_a = (await client.get("/api/v1/models", headers=hdr_a)).json()
            assert [row["id"] for row in listed_a] == [candidate_id]
            listed_b = (await client.get("/api/v1/models", headers=hdr_b)).json()
            assert listed_b == []

            # Candidate alone is not enough: predictions fall back until promoted.
            before = await client.post(
                "/api/v1/ml/stockout/predict",
                headers=hdr_a,
                json=_high_risk_payload(),
            )
            assert before.status_code == 200, before.text
            assert before.json()["prediction_mode"] == "rule_based_fallback"

            promoted = await client.post(f"/api/v1/models/{candidate_id}/promote", headers=hdr_a)
            assert promoted.status_code == 200, promoted.text
            promoted_body = promoted.json()
            assert promoted_body["status"] == "promoted"
            assert promoted_body["promoted_at"] is not None
            gate = promoted_body["metrics"]["promotion_gate"]
            assert gate["owner_approved"] is True
            assert gate["passed"] is True
            assert gate["reasons"] == []

            high = await client.post(
                "/api/v1/ml/stockout/predict",
                headers=hdr_a,
                json=_high_risk_payload(),
            )
            assert high.status_code == 200, high.text
            high_body = high.json()
            assert high_body["model_version_id"] == candidate_id
            assert high_body["model_name"] == STOCKOUT_MODEL_NAME
            assert high_body["model_version"] == candidate["version"]
            assert high_body["prediction_mode"] == "promoted_model"
            assert high_body["validation_scope"] == "synthetic_validation_only"
            assert high_body["missing_inputs"] == []
            assert high_body["confidence"] == "medium"
            _assert_monotonic(high_body)
            names_30d = {entry["feature"] for entry in high_body["feature_contributions"]["30d"]}
            assert {"intercept", "coverage_gap", "delay_rate", "disruption_severity"} <= (names_30d)

            low = await client.post(
                "/api/v1/ml/stockout/predict",
                headers=hdr_a,
                json=_low_risk_payload(),
            )
            assert low.status_code == 200, low.text
            low_body = low.json()
            _assert_monotonic(low_body)
            assert low_body["horizon_30d_probability"] < high_body["horizon_30d_probability"]
            substitutable_entry = next(
                entry
                for entry in low_body["feature_contributions"]["30d"]
                if entry["feature"] == "substitutable"
            )
            assert substitutable_entry["contribution"] <= 0.0

            # Missing inputs flow through the promoted path too.
            sparse = await client.post(
                "/api/v1/ml/stockout/predict",
                headers=hdr_a,
                json={"sku_id": "SKU-SPARSE"},
            )
            assert sparse.status_code == 200, sparse.text
            sparse_body = sparse.json()
            assert sparse_body["prediction_mode"] == "promoted_model"
            assert sparse_body["missing_inputs"]
            assert sparse_body["confidence"] == "low"
            assert float(sparse_body["data_quality_score"]) < 0.5

            # Another tenant cannot use tenant A's promoted model.
            other_tenant = await client.post(
                "/api/v1/ml/stockout/predict",
                headers=hdr_b,
                json=_high_risk_payload(),
            )
            assert other_tenant.status_code == 200, other_tenant.text
            assert other_tenant.json()["prediction_mode"] == "rule_based_fallback"

            audit_rows = (await client.get("/api/v1/audit", headers=hdr_a)).json()
            event_types = {row["event_type"] for row in audit_rows}
            assert "ml.stockout_candidate_registered" in event_types
            assert "ml.stockout_prediction_created" in event_types
    finally:
        await db.dispose()


async def test_stockout_promotion_gate_rejects_failing_candidate() -> None:
    db = await make_sqlite_test_db()
    try:
        app = create_app(settings=_cfg(), db_handle=db)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            hdr = await _register(client, "stockout-gate")
            evaluated = await client.post("/api/v1/ml/stockout/evaluate", headers=hdr)
            assert evaluated.status_code == 201, evaluated.text
            candidate_id = evaluated.json()["id"]

            async with db.session_factory() as session:
                row = (
                    await session.execute(
                        select(MLModelVersionModel).where(
                            MLModelVersionModel.id == UUID(candidate_id)
                        )
                    )
                ).scalar_one()
                metrics = copy.deepcopy(row.metrics)
                for key in ("7d", "14d", "30d"):
                    horizon = metrics["horizons"][key]
                    horizon["test"]["recall"] = 0.1
                    horizon["test"]["false_alert_rate"] = 0.9
                    horizon["test"]["brier_score"] = 0.99
                    horizon["test"]["sample_count"] = 5
                    horizon["validation"]["brier_score"] = 0.01
                row.metrics = metrics
                await session.commit()

            rejected = await client.post(f"/api/v1/models/{candidate_id}/promote", headers=hdr)
            assert rejected.status_code == 409, rejected.text
            assert "promotion gate failed" in rejected.text.lower()
            assert "insufficient_test_samples" in rejected.text
            assert "recall_below_threshold" in rejected.text
            assert "false_alert_rate_above_threshold" in rejected.text

            listed = (await client.get("/api/v1/models", headers=hdr)).json()
            assert listed[0]["id"] == candidate_id
            assert listed[0]["status"] == "candidate"
            assert listed[0]["promoted_at"] is None
    finally:
        await db.dispose()


async def test_promoted_stockout_model_is_not_reused_for_legacy_delay_predictions() -> None:
    db = await make_sqlite_test_db()
    try:
        app = create_app(settings=_cfg(), db_handle=db)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            hdr = await _register(client, "stockout-separation")
            evaluated = await client.post("/api/v1/ml/stockout/evaluate", headers=hdr)
            assert evaluated.status_code == 201, evaluated.text
            model_id = evaluated.json()["id"]
            promoted = await client.post(f"/api/v1/models/{model_id}/promote", headers=hdr)
            assert promoted.status_code == 200, promoted.text

            legacy_payload = {
                "entity_type": "supplier",
                "entity_id": "SUP-TW-001",
                "lead_time_days": 30,
                "on_time_rate": 0.8,
                "active_disruption": True,
                "horizon_days": 14,
            }
            generic = await client.post("/api/v1/predictions", headers=hdr, json=legacy_payload)
            assert generic.status_code == 409, generic.text
            assert "supplier delay model" in generic.text.lower()

            explicit = await client.post(
                "/api/v1/predictions",
                headers=hdr,
                json={**legacy_payload, "model_id": model_id},
            )
            assert explicit.status_code == 409, explicit.text
            assert "not a supplier delay risk model" in explicit.text.lower()
    finally:
        await db.dispose()
