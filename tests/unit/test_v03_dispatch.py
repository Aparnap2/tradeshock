"""M6 unit tests: governed HTTP action dispatch, controlled receiver, read-back, recovery."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from tests.unit.db_helpers import make_sqlite_test_db

from tradeshock_api.action_receiver import create_receiver_app
from tradeshock_api.services_dispatch import dispatch_approved_action, recover_stale_dispatches
from tradeshock_contracts.config import AppSettings, Environment
from tradeshock_database.lifecycle_models import ActionDispatchModel, ActionRequestModel
from tradeshock_database.models import TenantModel
from tradeshock_domain.errors import ConflictError
from tradeshock_domain.idempotency import compute_payload_hash


def _dispatch_settings(
    *, enabled: bool = True, url: str | None = "http://receiver.test"
) -> AppSettings:
    return AppSettings(
        _env_file=None,  # type: ignore[call-arg]
        environment=Environment.TEST,
        database_url="sqlite+aiosqlite:///:memory:",
        session_secret="m6-test-secret-minimum-32-characters-0000000000",  # type: ignore[arg-type]
        action_dispatch_enabled=enabled,
        action_receiver_base_url=url,
        action_dispatch_max_retries=1,
    )


async def _seed_approved_action(
    db: object, *, idempotency_key: str = "idem-m6-1"
) -> tuple[TenantModel, ActionRequestModel]:
    payload = {"po_number": "PO-1001", "note": "synthetic_validation_only ETA confirmation"}
    payload_hash = compute_payload_hash(payload)
    async with db.session_factory() as session:  # type: ignore[attr-defined]
        tenant = TenantModel(id=uuid4(), name="M6 Corp", slug=f"m6-{uuid4().hex[:6]}")
        session.add(tenant)
        await session.flush()
        action = ActionRequestModel(
            id=uuid4(),
            tenant_id=tenant.id,
            action_type="draft_supplier_communication",
            payload=payload,
            payload_hash=payload_hash,
            idempotency_key=idempotency_key,
            approval_status="approved",
            approved_payload_hash=payload_hash,
            approval_expires_at=datetime.now(UTC) + timedelta(hours=1),
            dry_run=False,
        )
        session.add(action)
        await session.commit()
    return tenant, action


async def test_dispatch_disabled_fails_closed() -> None:
    db = await make_sqlite_test_db()
    try:
        _tenant, action = await _seed_approved_action(db)
        async with db.session_factory() as session:
            with pytest.raises(ConflictError):
                await dispatch_approved_action(
                    session,
                    _dispatch_settings(enabled=False, url=None),
                    action,
                    effective_payload=action.payload,
                    correlation_id="cid-disabled",
                )
    finally:
        await db.dispose()


async def test_receiver_and_dispatch_end_to_end_and_conflict(tmp_path: Path) -> None:
    receiver_app = create_receiver_app(tmp_path / "receiver.sqlite3")
    db = await make_sqlite_test_db()
    try:
        tenant, action = await _seed_approved_action(db)
        async with AsyncClient(
            transport=ASGITransport(app=receiver_app), base_url="http://receiver.test"
        ) as client:
            async with db.session_factory() as session:
                act = (
                    await session.execute(
                        select(ActionRequestModel).where(ActionRequestModel.id == action.id)
                    )
                ).scalar_one()
                d1 = await dispatch_approved_action(
                    session,
                    _dispatch_settings(),
                    act,
                    effective_payload=act.payload,
                    correlation_id="cid-m6-1",
                    client=client,
                )
                assert d1.status == "verified"
                assert d1.receipt_id is not None
                assert act.execution_status == "executed"
                assert act.verification_status == "verified"

                # Duplicate dispatch reuses verified receipt with zero duplicate delivery.
                d2 = await dispatch_approved_action(
                    session,
                    _dispatch_settings(),
                    act,
                    effective_payload=act.payload,
                    correlation_id="cid-m6-2",
                    client=client,
                )
                assert d2.id == d1.id
                assert d2.receipt_id == d1.receipt_id

            # Receiver must reject same idempotency key with different payload hash (409).
            conflict = await client.post(
                "/deliveries",
                headers={"Idempotency-Key": action.idempotency_key},
                json={
                    "idempotency_key": action.idempotency_key,
                    "action_type": action.action_type,
                    "payload_hash": "0" * 64,
                    "payload": {"tampered": True},
                },
            )
            assert conflict.status_code == 409

            # Read-back still returns original intact receipt.
            rb = await client.get(f"/deliveries/{action.idempotency_key}")
            assert rb.status_code == 200
            assert rb.json()["receipt_id"] == d1.receipt_id
            assert rb.json()["payload_hash"] == action.payload_hash
            assert tenant.id is not None
    finally:
        await db.dispose()


async def test_readback_mismatch_marks_action_failed() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            return httpx.Response(
                201,
                json={
                    "receipt_id": "rcpt-good",
                    "payload_hash": action_hash,
                },
            )
        return httpx.Response(
            200,
            json={
                "receipt_id": "rcpt-TAMPERED",
                "payload_hash": "f" * 64,
            },
        )

    db = await make_sqlite_test_db()
    try:
        _tenant, action = await _seed_approved_action(db, idempotency_key="idem-mismatch")
        action_hash = action.payload_hash
        async with (
            httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client,
            db.session_factory() as session,
        ):
            act = (
                await session.execute(
                    select(ActionRequestModel).where(ActionRequestModel.id == action.id)
                )
            ).scalar_one()
            dispatch = await dispatch_approved_action(
                session,
                _dispatch_settings(),
                act,
                effective_payload=act.payload,
                correlation_id="cid-mismatch",
                client=client,
            )
        assert dispatch.status == "failed"
        assert act.verification_status == "failed"
        assert act.execution_status == "failed"
    finally:
        await db.dispose()


async def test_stale_dispatch_recovery_verifies_without_duplicate(tmp_path: Path) -> None:
    receiver_app = create_receiver_app(tmp_path / "recover.sqlite3")
    db = await make_sqlite_test_db()
    try:
        tenant, action = await _seed_approved_action(db, idempotency_key="idem-recover")
        async with db.session_factory() as session:
            stale = ActionDispatchModel(
                id=uuid4(),
                tenant_id=tenant.id,
                action_id=action.id,
                idempotency_key=action.idempotency_key,
                target_url="http://receiver.test/deliveries",
                payload_hash=action.payload_hash,
                status="sent",
                attempts=1,
                lease_owner="dead-worker",
                lease_expires_at=datetime.now(UTC) - timedelta(minutes=5),
            )
            session.add(stale)
            await session.commit()
            stale_id = stale.id

        async with (
            AsyncClient(
                transport=ASGITransport(app=receiver_app), base_url="http://receiver.test"
            ) as client,
            db.session_factory() as session,
        ):
            recovered = await recover_stale_dispatches(
                session,
                _dispatch_settings(),
                client=client,
            )
            assert recovered == [stale_id]
            refreshed = (
                await session.execute(
                    select(ActionDispatchModel).where(ActionDispatchModel.id == stale_id)
                )
            ).scalar_one()
            assert refreshed.status == "verified"
            assert refreshed.receipt_id is not None
    finally:
        await db.dispose()
