"""Full-surface PG16 audit: sandbox/policy hard-blocks and ML pipeline invariants."""

from __future__ import annotations

import os
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from ml.pipeline import (
    generate_synthetic_delivery_samples,
    run_synthetic_delay_experiment,
    temporal_split,
)

from tradeshock_api.main import create_app
from tradeshock_contracts.config import AppSettings, Environment
from tradeshock_database.session import create_database_handle

PG_URL = os.getenv("TEST_POSTGRES_URL")


def test_ml_temporal_split_reproducibility_and_scope() -> None:
    samples = generate_synthetic_delivery_samples(120)
    train, val, test = temporal_split(samples)
    assert len(train) + len(val) + len(test) == 120
    assert max(s.period_index for s in train) <= min(s.period_index for s in val)
    assert max(s.period_index for s in val) <= min(s.period_index for s in test)
    assert all(s.is_synthetic for s in samples)

    r1 = run_synthetic_delay_experiment()
    r2 = run_synthetic_delay_experiment()
    assert r1 == r2
    assert r1["validation_scope"] == "synthetic_validation_only"
    assert 0.0 <= r1["test"]["brier_score"] <= 1.0
    assert any("synthetic data" in lim.lower() for lim in r1["limitations"])


@pytest.mark.integration
@pytest.mark.skipif(not PG_URL, reason="TEST_POSTGRES_URL not set")
async def test_pg_sandbox_policy_hard_blocks_and_ml_governance() -> None:
    assert PG_URL is not None
    cfg = AppSettings(
        _env_file=None,  # type: ignore[call-arg]
        environment=Environment.TEST,
        database_url=PG_URL,
        session_secret="pg-surface-audit-secret-minimum-32-chars-00000",  # type: ignore[arg-type]
        argon2_time_cost=1,
        argon2_memory_cost_kib=8192,
        action_dispatch_enabled=False,
        action_receiver_base_url=None,
    )
    db = create_database_handle(cfg.async_database_url, connect_timeout_seconds=5.0)
    app = create_app(settings=cfg, db_handle=db)
    stamp = uuid4().hex[:8]
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            reg = await client.post(
                "/api/v1/auth/register",
                json={
                    "tenant_name": f"Surface Audit {stamp}",
                    "tenant_slug": f"surf-{stamp}",
                    "email": f"owner-{stamp}@example.com",
                    "display_name": "Audit Owner",
                    "password": "StrongPassword!2026",
                },
            )
            assert reg.status_code == 201
            hdr = {"Authorization": f"Bearer {reg.json()['access_token']}"}

            # 1. Every forbidden autonomous action & unknown action type must fail closed (403).
            for bad_action in (
                "execute_payment",
                "autonomous_purchase",
                "autonomous_supplier_switch",
                "wire_transfer",
                "modify_erp_direct",
                "unknown_unlisted_action",
            ):
                res = await client.post(
                    "/api/v1/actions",
                    headers=hdr,
                    json={
                        "action_type": bad_action,
                        "payload": {"amount": 10000},
                        "idempotency_key": f"forbid-{bad_action}-{stamp}",
                        "dry_run": True,
                    },
                )
                assert res.status_code == 403, (
                    f"Expected 403 for {bad_action}, got {res.status_code}"
                )

            # 2. Approved action executes in dry-run sandbox cleanly, fails closed on live dispatch.
            ok_act = await client.post(
                "/api/v1/actions",
                headers=hdr,
                json={
                    "action_type": "draft_supplier_communication",
                    "payload": {"po_number": "PO-SBX-1"},
                    "idempotency_key": f"sbx-dry-{stamp}",
                    "dry_run": True,
                },
            )
            assert ok_act.status_code == 201
            act_id = ok_act.json()["id"]
            # Unapproved execution rejected.
            unappr = await client.post(
                f"/api/v1/actions/{act_id}/execute",
                headers=hdr,
                json={"dry_run": True},
            )
            assert unappr.status_code == 403
            assert (
                await client.post(
                    f"/api/v1/approvals/{act_id}", headers=hdr, json={"decision": "approved"}
                )
            ).status_code == 200
            # Tampered payload rejected before execution.
            tampered = await client.post(
                f"/api/v1/actions/{act_id}/execute",
                headers=hdr,
                json={"dry_run": True, "payload": {"po_number": "PO-TAMPERED"}},
            )
            assert tampered.status_code == 409
            # Live dispatch while ACTION_DISPATCH_ENABLED=false fails closed (409).
            live_off = await client.post(
                f"/api/v1/actions/{act_id}/execute",
                headers=hdr,
                json={"dry_run": False},
            )
            assert live_off.status_code == 409
            # Dry-run sandbox succeeds and verifies hash with external_side_effect=False.
            sbx = await client.post(
                f"/api/v1/actions/{act_id}/execute",
                headers=hdr,
                json={"dry_run": True},
            )
            assert sbx.status_code == 200
            assert sbx.json()["execution_result"]["mode"] == "dry_run_sandbox"
            assert sbx.json()["verification_status"] == "verified"
            assert sbx.json()["verification_evidence"]["external_side_effect"] is False

            # 3. ML pipeline governance: candidate cannot predict until promoted by owner.
            no_model = await client.post(
                "/api/v1/predictions",
                headers=hdr,
                json={
                    "entity_type": "supplier",
                    "entity_id": "SUP-1",
                    "lead_time_days": 28,
                    "on_time_rate": 0.85,
                    "active_disruption": True,
                },
            )
            assert no_model.status_code == 409

            cand = await client.post("/api/v1/models/run-synthetic-baseline", headers=hdr)
            assert cand.status_code == 201
            model_id = cand.json()["id"]
            assert cand.json()["status"] == "candidate"
            assert cand.json()["validation_scope"] == "synthetic_validation_only"

            unpromoted = await client.post(
                "/api/v1/predictions",
                headers=hdr,
                json={
                    "model_id": model_id,
                    "entity_type": "supplier",
                    "entity_id": "SUP-1",
                    "lead_time_days": 28,
                    "on_time_rate": 0.85,
                    "active_disruption": True,
                },
            )
            assert unpromoted.status_code == 409

            prom = await client.post(f"/api/v1/models/{model_id}/promote", headers=hdr)
            assert prom.status_code == 200
            assert prom.json()["status"] == "promoted"

            pred = await client.post(
                "/api/v1/predictions",
                headers=hdr,
                json={
                    "model_id": model_id,
                    "entity_type": "supplier",
                    "entity_id": "SUP-1",
                    "lead_time_days": 28,
                    "on_time_rate": 0.85,
                    "active_disruption": True,
                },
            )
            assert pred.status_code == 201
            body = pred.json()
            assert body["validation_scope"] == "synthetic_validation_only"
            assert 0.0 <= float(body["predicted_probability"]) <= 1.0
            assert body["limitations"]

            # Audit trail confirms policy denials + dry-run + ML prediction recorded.
            audit_types = {
                row["event_type"] for row in (await client.get("/api/v1/audit", headers=hdr)).json()
            }
            assert "action.policy_denied" in audit_types
            assert "action.executed_and_verified" in audit_types
            assert "ml.candidate_registered" in audit_types
            assert "ml.prediction_created" in audit_types
    finally:
        await db.dispose()
