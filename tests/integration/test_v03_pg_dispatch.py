"""M6 PostgreSQL 16 integration: concurrent action execution yields one dispatch & receipt."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from tradeshock_api.action_receiver import create_receiver_app
from tradeshock_api.services_dispatch import dispatch_approved_action
from tradeshock_contracts.config import AppSettings, Environment
from tradeshock_database.lifecycle_models import ActionDispatchModel, ActionRequestModel
from tradeshock_database.models import TenantModel
from tradeshock_database.session import create_database_handle
from tradeshock_domain.idempotency import compute_payload_hash

PG_URL = os.getenv("TEST_POSTGRES_URL")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not PG_URL, reason="TEST_POSTGRES_URL not set"),
]


def _pg_settings() -> AppSettings:
    assert PG_URL is not None
    return AppSettings(
        _env_file=None,  # type: ignore[call-arg]
        environment=Environment.TEST,
        database_url=PG_URL,
        session_secret="pg-m6-test-secret-minimum-32-characters-000000",  # type: ignore[arg-type]
        action_dispatch_enabled=True,
        action_receiver_base_url="http://receiver.test",
        action_dispatch_max_retries=1,
    )


async def test_pg_concurrent_dispatch_yields_single_outbox_and_receipt(tmp_path: Path) -> None:
    cfg = _pg_settings()
    db = create_database_handle(cfg.async_database_url, connect_timeout_seconds=5.0)
    receiver_app = create_receiver_app(tmp_path / "pg-receiver.sqlite3")
    payload = {"po_number": "PO-PG-9", "note": "synthetic_validation_only"}
    phash = compute_payload_hash(payload)
    try:
        async with db.session_factory() as session:
            tenant = TenantModel(id=uuid4(), name="PG Dispatch", slug=f"pg-disp-{uuid4().hex[:8]}")
            session.add(tenant)
            await session.flush()
            action = ActionRequestModel(
                id=uuid4(),
                tenant_id=tenant.id,
                action_type="draft_supplier_communication",
                payload=payload,
                payload_hash=phash,
                idempotency_key=f"idem-pg-{uuid4().hex[:8]}",
                approval_status="approved",
                approved_payload_hash=phash,
                approval_expires_at=datetime.now(UTC) + timedelta(hours=1),
                dry_run=False,
            )
            session.add(action)
            await session.commit()
            tenant_id = tenant.id
            action_id = action.id
            idem_key = action.idempotency_key

        async with AsyncClient(
            transport=ASGITransport(app=receiver_app), base_url="http://receiver.test"
        ) as client:

            async def _worker(wid: str) -> str:
                async with db.session_factory() as s:
                    act = (
                        await s.execute(
                            select(ActionRequestModel)
                            .where(ActionRequestModel.id == action_id)
                            .with_for_update()
                        )
                    ).scalar_one()
                    disp = await dispatch_approved_action(
                        s,
                        cfg,
                        act,
                        effective_payload=act.payload,
                        correlation_id=f"cid-{wid}",
                        worker_id=wid,
                        client=client,
                    )
                    return disp.receipt_id or ""

            r1, r2 = await asyncio.gather(_worker("w1"), _worker("w2"))
            assert r1 != "" and r1 == r2

            rb = await client.get(f"/deliveries/{idem_key}")
            assert rb.status_code == 200
            assert rb.json()["receipt_id"] == r1

        async with db.session_factory() as session:
            rows = (
                (
                    await session.execute(
                        select(ActionDispatchModel).where(
                            ActionDispatchModel.tenant_id == tenant_id,
                            ActionDispatchModel.action_id == action_id,
                        )
                    )
                )
                .scalars()
                .all()
            )
            assert len(rows) == 1
            assert rows[0].status == "verified"
    finally:
        await db.dispose()
