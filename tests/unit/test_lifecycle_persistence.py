"""Persisted canonical lifecycle phase advancement tests."""

from __future__ import annotations

from uuid import UUID

from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from tests.unit.db_helpers import make_sqlite_test_db

from tradeshock_api.main import create_app
from tradeshock_contracts.config import AppSettings, Environment
from tradeshock_database.lifecycle_models import ActionRequestModel, InvestigationModel
from tradeshock_database.session import DatabaseHandle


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
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": f"Tenant {slug}",
            "tenant_slug": slug,
            "email": f"{slug}@example.com",
            "display_name": "Lifecycle Tester",
            "password": "StrongPassword!123",
        },
    )
    assert reg.status_code == 201, reg.text
    return {"Authorization": f"Bearer {reg.json()['access_token']}"}


async def _phase_row(db: DatabaseHandle, inv_id: str) -> InvestigationModel:
    inv_uuid = UUID(inv_id)
    async with db.session_factory() as session:
        row = (
            await session.execute(
                select(InvestigationModel).where(InvestigationModel.id == inv_uuid)
            )
        ).scalar_one()
        return row


async def test_investigation_lifecycle_advances_through_approval_dispatch_verification() -> None:
    db = await make_sqlite_test_db()
    try:
        app = create_app(settings=_cfg(), db_handle=db)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            hdr = await _register(client, "lifecycle-flow")
            seeded = await client.post("/api/v1/imports/seed-synthetic-demo", headers=hdr)
            assert seeded.status_code == 201, seeded.text

            ev = await client.post(
                "/api/v1/events/ingest",
                headers=hdr,
                json={
                    "title": "Kaohsiung port shutdown disrupts TWKHH cargo",
                    "body": "Major berth closure in Taiwan at TWKHH.",
                    "severity": "high",
                    "is_synthetic": True,
                },
            )
            assert ev.status_code == 201, ev.text

            inv_resp = await client.post(
                "/api/v1/investigations",
                headers=hdr,
                json={"event_id": ev.json()["id"], "disruption_days": 30},
            )
            assert inv_resp.status_code == 201, inv_resp.text
            inv_body = inv_resp.json()
            inv_id = inv_body["id"]
            assert inv_body["lifecycle_phase"] == "decision_ready"
            assert inv_body["lifecycle_reason"]

            # Same event cannot create a duplicate investigation; reassess in place.
            duplicate = await client.post(
                "/api/v1/investigations",
                headers=hdr,
                json={"event_id": ev.json()["id"], "disruption_days": 30},
            )
            assert duplicate.status_code == 409

            row = await _phase_row(db, inv_id)
            assert row.lifecycle_phase == "decision_ready"
            assert row.lifecycle_reason
            lifecycle_steps = [
                str(entry["step"])
                for entry in row.trace_log
                if str(entry.get("step", "")).startswith("lifecycle:")
            ]
            assert lifecycle_steps == [
                "lifecycle:detected",
                "lifecycle:corroborated",
                "lifecycle:exposure_scoped",
                "lifecycle:stockout_scored",
                "lifecycle:investigated",
                "lifecycle:decision_ready",
            ]

            recs = (await client.get("/api/v1/recommendations", headers=hdr)).json()
            assert recs
            action = await client.post(
                "/api/v1/actions",
                headers=hdr,
                json={
                    "recommendation_id": recs[0]["id"],
                    "action_type": "draft_supplier_communication",
                    "payload": {"supplier_code": "SUP-TW-001", "message": "Confirm ETA"},
                    "idempotency_key": "lifecycle-comm-1",
                    "dry_run": True,
                },
            )
            assert action.status_code == 201, action.text
            action_id = action.json()["id"]
            assert (await _phase_row(db, inv_id)).lifecycle_phase == "decision_ready"

            approved = await client.post(
                f"/api/v1/approvals/{action_id}",
                headers=hdr,
                json={"decision": "approved", "expires_in_seconds": 3600},
            )
            assert approved.status_code == 200, approved.text
            row = await _phase_row(db, inv_id)
            assert row.lifecycle_phase == "approved"
            async with db.session_factory() as session:
                act = (
                    await session.execute(
                        select(ActionRequestModel).where(ActionRequestModel.id == UUID(action_id))
                    )
                ).scalar_one()
                assert act.approval_status == "approved"

            executed = await client.post(
                f"/api/v1/actions/{action_id}/execute",
                headers=hdr,
                json={"dry_run": True},
            )
            assert executed.status_code == 200, executed.text
            row = await _phase_row(db, inv_id)
            assert row.lifecycle_phase == "verified"
            lifecycle_steps = [
                str(entry["step"])
                for entry in row.trace_log
                if str(entry.get("step", "")).startswith("lifecycle:")
            ]
            assert lifecycle_steps[-3:] == [
                "lifecycle:approved",
                "lifecycle:dispatched",
                "lifecycle:verified",
            ]

            # Reassessment reopens the persisted investigation rather than duplicating it.
            reassessed = await client.post(
                f"/api/v1/investigations/{inv_id}/reassess",
                headers=hdr,
                json={"reason": "new supplier evidence", "disruption_days": 30},
            )
            assert reassessed.status_code == 200, reassessed.text
            re_body = reassessed.json()
            assert re_body["id"] == inv_id
            assert re_body["lifecycle_phase"] == "decision_ready"
            row = await _phase_row(db, inv_id)
            assert row.lifecycle_phase == "decision_ready"
            all_steps = [
                str(entry["step"])
                for entry in row.trace_log
                if str(entry.get("step", "")).startswith("lifecycle:")
            ]
            assert "lifecycle:needs_more_evidence" in all_steps
            assert all_steps.count("lifecycle:needs_more_evidence") == 1
            reopen_entries = [
                entry
                for entry in row.trace_log
                if entry.get("step") == "lifecycle:needs_more_evidence"
            ]
            assert "new supplier evidence" in str(reopen_entries[0]["reason"])
            async with db.session_factory() as session:
                rows = (
                    (
                        await session.execute(
                            select(InvestigationModel).where(
                                InvestigationModel.event_id == UUID(ev.json()["id"])
                            )
                        )
                    )
                    .scalars()
                    .all()
                )
                assert len(rows) == 1
    finally:
        await db.dispose()


async def test_zero_exposure_investigation_closes_with_reason() -> None:
    db = await make_sqlite_test_db()
    try:
        app = create_app(settings=_cfg(), db_handle=db)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            hdr = await _register(client, "lifecycle-no-exposure")
            seeded = await client.post("/api/v1/imports/seed-synthetic-demo", headers=hdr)
            assert seeded.status_code == 201, seeded.text
            ev = await client.post(
                "/api/v1/events/ingest",
                headers=hdr,
                json={
                    "title": "Local bakery opens new storefront in Ohio",
                    "body": "A neighborhood bakery opened a new storefront serving pastries.",
                    "category": "operational",
                    "severity": "low",
                    "is_synthetic": True,
                },
            )
            assert ev.status_code == 201, ev.text
            inv_resp = await client.post(
                "/api/v1/investigations",
                headers=hdr,
                json={"event_id": ev.json()["id"], "disruption_days": 30},
            )
            assert inv_resp.status_code == 201, inv_resp.text
            row = await _phase_row(db, inv_resp.json()["id"])
            assert row.lifecycle_phase == "closed_no_exposure"
            assert row.lifecycle_reason == "no_matching_suppliers"
            assert row.status == "closed_no_exposure"
    finally:
        await db.dispose()
