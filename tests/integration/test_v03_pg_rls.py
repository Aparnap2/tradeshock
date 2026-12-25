"""M7 PostgreSQL 16 integration: fail-closed RLS on new v0.3 tenant tables."""

from __future__ import annotations

import os
from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import text

from tradeshock_contracts.config import AppSettings, Environment
from tradeshock_database.lifecycle_models import (
    ActionDispatchModel,
    ActionRequestModel,
    EventCorroborationModel,
    EventModel,
)
from tradeshock_database.models import TenantModel
from tradeshock_database.session import create_database_handle

PG_URL = os.getenv("TEST_POSTGRES_URL")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not PG_URL, reason="TEST_POSTGRES_URL not set"),
]


async def test_pg_rls_enforced_on_v03_corroborations_and_dispatches() -> None:
    assert PG_URL is not None
    cfg = AppSettings(
        _env_file=None,  # type: ignore[call-arg]
        environment=Environment.TEST,
        database_url=PG_URL,
        session_secret="pg-m7-rls-secret-minimum-32-characters-00000000",  # type: ignore[arg-type]
    )
    db = create_database_handle(cfg.async_database_url, connect_timeout_seconds=5.0)
    role_name = f"ts_v03_rls_{uuid4().hex[:8]}"
    try:
        async with db.session_factory() as session:
            t_a = TenantModel(id=uuid4(), name="RLS A", slug=f"rls-a-{uuid4().hex[:6]}")
            t_b = TenantModel(id=uuid4(), name="RLS B", slug=f"rls-b-{uuid4().hex[:6]}")
            session.add_all([t_a, t_b])
            await session.flush()

            ev_a = EventModel(
                id=uuid4(),
                tenant_id=t_a.id,
                title="Event A",
                body="Body A",
                sanitized_body="Body A",
                category="logistics",
                severity="high",
                fingerprint=uuid4().hex.ljust(64, "a"),
                retrieved_at=datetime.now(UTC),
                is_synthetic=True,
            )
            ev_b = EventModel(
                id=uuid4(),
                tenant_id=t_b.id,
                title="Event B",
                body="Body B",
                sanitized_body="Body B",
                category="logistics",
                severity="high",
                fingerprint=uuid4().hex.ljust(64, "b"),
                retrieved_at=datetime.now(UTC),
                is_synthetic=True,
            )
            session.add_all([ev_a, ev_b])
            await session.flush()

            session.add_all(
                [
                    EventCorroborationModel(
                        id=uuid4(),
                        tenant_id=t_a.id,
                        event_id=ev_a.id,
                        source_key="domain:alpha.example",
                        source_domain="alpha.example",
                        observed_title="Obs A",
                        observed_at=datetime.now(UTC),
                        reliability_score=Decimal("0.70"),
                        similarity_score=Decimal("1.0000"),
                        match_kind="origin",
                    ),
                    EventCorroborationModel(
                        id=uuid4(),
                        tenant_id=t_b.id,
                        event_id=ev_b.id,
                        source_key="domain:beta.example",
                        source_domain="beta.example",
                        observed_title="Obs B",
                        observed_at=datetime.now(UTC),
                        reliability_score=Decimal("0.70"),
                        similarity_score=Decimal("1.0000"),
                        match_kind="origin",
                    ),
                ]
            )
            act_a = ActionRequestModel(
                id=uuid4(),
                tenant_id=t_a.id,
                action_type="draft_supplier_communication",
                payload={"t": "a"},
                payload_hash="a" * 64,
                idempotency_key=f"rls-a-{uuid4().hex[:8]}",
            )
            act_b = ActionRequestModel(
                id=uuid4(),
                tenant_id=t_b.id,
                action_type="draft_supplier_communication",
                payload={"t": "b"},
                payload_hash="b" * 64,
                idempotency_key=f"rls-b-{uuid4().hex[:8]}",
            )
            session.add_all([act_a, act_b])
            await session.flush()

            session.add_all(
                [
                    ActionDispatchModel(
                        id=uuid4(),
                        tenant_id=t_a.id,
                        action_id=act_a.id,
                        idempotency_key=act_a.idempotency_key,
                        target_url="http://receiver.test/deliveries",
                        payload_hash="a" * 64,
                        status="pending",
                    ),
                    ActionDispatchModel(
                        id=uuid4(),
                        tenant_id=t_b.id,
                        action_id=act_b.id,
                        idempotency_key=act_b.idempotency_key,
                        target_url="http://receiver.test/deliveries",
                        payload_hash="b" * 64,
                        status="pending",
                    ),
                ]
            )
            await session.commit()

            # Create dedicated non-owner, non-superuser probe role and grant SELECT.
            await session.execute(text(f"CREATE ROLE {role_name} NOLOGIN NOSUPERUSER NOBYPASSRLS"))
            await session.execute(text(f"GRANT USAGE ON SCHEMA events, actions TO {role_name}"))
            await session.execute(
                text(
                    f"GRANT SELECT ON events.event_corroborations, actions.action_dispatches "
                    f"TO {role_name}"
                )
            )
            await session.commit()

            # Without app.current_tenant_id, non-owner role sees zero rows on both tables.
            await session.execute(text(f"SET LOCAL ROLE {role_name}"))
            c_none = (
                await session.execute(
                    text(
                        "SELECT COUNT(*) FROM events.event_corroborations "
                        "WHERE event_id IN (CAST(:ea AS uuid), CAST(:eb AS uuid))"
                    ),
                    {"ea": str(ev_a.id), "eb": str(ev_b.id)},
                )
            ).scalar_one()
            d_none = (
                await session.execute(
                    text(
                        "SELECT COUNT(*) FROM actions.action_dispatches "
                        "WHERE action_id IN (CAST(:aa AS uuid), CAST(:ab AS uuid))"
                    ),
                    {"aa": str(act_a.id), "ab": str(act_b.id)},
                )
            ).scalar_one()
            assert int(c_none) == 0
            assert int(d_none) == 0

            # Scoped to tenant A, only tenant A rows are visible.
            await session.execute(
                text("SELECT set_config('app.current_tenant_id', :tid, true)"),
                {"tid": str(t_a.id)},
            )
            c_a = (
                await session.execute(
                    text(
                        "SELECT source_domain FROM events.event_corroborations "
                        "WHERE event_id IN (CAST(:ea AS uuid), CAST(:eb AS uuid))"
                    ),
                    {"ea": str(ev_a.id), "eb": str(ev_b.id)},
                )
            ).fetchall()
            d_a = (
                await session.execute(
                    text(
                        "SELECT tenant_id FROM actions.action_dispatches "
                        "WHERE action_id IN (CAST(:aa AS uuid), CAST(:ab AS uuid))"
                    ),
                    {"aa": str(act_a.id), "ab": str(act_b.id)},
                )
            ).fetchall()
            assert [r[0] for r in c_a] == ["alpha.example"]
            assert [str(r[0]) for r in d_a] == [str(t_a.id)]
            await session.rollback()
    finally:
        async with db.session_factory() as cleanup:
            await cleanup.execute(
                text(
                    f"REVOKE ALL PRIVILEGES ON events.event_corroborations, "
                    f"actions.action_dispatches FROM {role_name}"
                )
            )
            await cleanup.execute(
                text(f"REVOKE ALL PRIVILEGES ON SCHEMA events, actions FROM {role_name}")
            )
            await cleanup.execute(text(f"DROP ROLE IF EXISTS {role_name}"))
            await cleanup.commit()
        await db.dispose()
