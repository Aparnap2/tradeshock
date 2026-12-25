"""v0.3 PostgreSQL 16 integration: concurrent lease claiming and crash recovery."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest
from sqlalchemy import select, text

from tradeshock_api.poll_sources import claim_due_sources, run_poll_cycle
from tradeshock_contracts.config import AppSettings, Environment
from tradeshock_database.lifecycle_models import (
    ConnectorRunModel,
    EventModel,
    EventSourceModel,
)
from tradeshock_database.models import TenantModel
from tradeshock_database.session import create_database_handle
from tradeshock_domain.connectors import RawEventRecord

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
        session_secret="pg-sched-test-secret-minimum-32-characters-000",  # type: ignore[arg-type]
        argon2_time_cost=1,
        argon2_memory_cost_kib=8192,
        db_connect_timeout_seconds=5.0,
    )


async def test_pg_concurrent_workers_claim_due_source_once() -> None:
    cfg = _pg_settings()
    db = create_database_handle(cfg.async_database_url, connect_timeout_seconds=5.0)
    try:
        async with db.session_factory() as session:
            # Ensure no unrelated due sources from prior runs distort the assertion.
            await session.execute(
                text(
                    "UPDATE sources.event_sources SET poll_interval_seconds = NULL "
                    "WHERE poll_interval_seconds IS NOT NULL"
                )
            )
            tenant = TenantModel(
                id=uuid4(),
                name="PG Sched Race",
                slug=f"pg-race-{uuid4().hex[:8]}",
            )
            source = EventSourceModel(
                id=uuid4(),
                tenant_id=tenant.id,
                name="race-synthetic-source",
                source_type="synthetic",
                poll_interval_seconds=120,
                next_poll_at=datetime.now(UTC) - timedelta(seconds=30),
                is_synthetic=True,
            )
            session.add(tenant)
            await session.flush()
            session.add(source)
            await session.commit()
            source_id = source.id
            tenant_id = tenant.id

        async def _claim(worker_id: str) -> list[object]:
            async with db.session_factory() as s:
                return list(
                    await claim_due_sources(
                        s,
                        worker_id=worker_id,
                        lease_seconds=180,
                        max_sources=5,
                    )
                )

        res_a, res_b = await asyncio.gather(_claim("worker-a"), _claim("worker-b"))
        claimed_total = len(res_a) + len(res_b)
        assert claimed_total == 1

        async with db.session_factory() as session:
            runs = (
                (
                    await session.execute(
                        select(ConnectorRunModel).where(
                            ConnectorRunModel.tenant_id == tenant_id,
                            ConnectorRunModel.source_id == source_id,
                        )
                    )
                )
                .scalars()
                .all()
            )
            assert len(runs) == 1
            assert runs[0].trigger_mode == "scheduled"
            assert runs[0].status == "running"
    finally:
        await db.dispose()


async def test_pg_stale_run_recovery_resyncs_without_duplicate_events() -> None:
    cfg = _pg_settings()
    db = create_database_handle(cfg.async_database_url, connect_timeout_seconds=5.0)
    fixed_record = RawEventRecord(
        external_id="syn-fixed-recovery-1",
        title="Synthetic: Kaohsiung berth closure impacts TWKHH",
        body=(
            "Synthetic fixture only (synthetic_validation_only). Kaohsiung berth "
            "closure suspends outbound container cargo in Taiwan (TWKHH)."
        ),
        source_url="https://example.org/notices/kaohsiung-recovery-1",
        category="logistics",
        severity="high",
        published_at=datetime(2026, 12, 24, 10, 0, tzinfo=UTC),
        is_synthetic=True,
    )
    try:
        async with db.session_factory() as session:
            await session.execute(
                text(
                    "UPDATE sources.event_sources SET poll_interval_seconds = NULL "
                    "WHERE poll_interval_seconds IS NOT NULL"
                )
            )
            tenant = TenantModel(
                id=uuid4(),
                name="PG Sched Recovery",
                slug=f"pg-recov-{uuid4().hex[:8]}",
            )
            source = EventSourceModel(
                id=uuid4(),
                tenant_id=tenant.id,
                name="recovery-synthetic-source",
                source_type="synthetic",
                poll_interval_seconds=180,
                next_poll_at=datetime.now(UTC) - timedelta(seconds=60),
                is_synthetic=True,
            )
            session.add(tenant)
            await session.flush()
            session.add(source)
            await session.commit()
            tenant_id = tenant.id
            source_id = source.id

        with patch(
            "tradeshock_api.services_connectors.fetch_source_records",
            new=AsyncMock(return_value=[fixed_record]),
        ):
            first = await run_poll_cycle(cfg, worker_id="worker-1", lease_seconds=120)
            assert first.claimed_count == 1
            assert first.succeeded_count == 1

            # Simulate a crashed worker leaving an expired lease and a stale running run.
            crashed_run_id = uuid4()
            past = datetime.now(UTC) - timedelta(seconds=30)
            async with db.session_factory() as session:
                src_row = (
                    await session.execute(
                        select(EventSourceModel).where(EventSourceModel.id == source_id)
                    )
                ).scalar_one()
                src_row.next_poll_at = past
                src_row.poll_lease_owner = "crashed-worker"
                src_row.poll_lease_expires_at = past
                session.add(
                    ConnectorRunModel(
                        id=crashed_run_id,
                        tenant_id=tenant_id,
                        source_id=source_id,
                        status="running",
                        trigger_mode="scheduled",
                        correlation_id="cid-crashed",
                        started_at=past - timedelta(minutes=5),
                    )
                )
                await session.commit()

            second = await run_poll_cycle(cfg, worker_id="worker-2", lease_seconds=120)
            assert str(crashed_run_id) in second.recovered_run_ids
            assert second.claimed_count == 1
            assert second.succeeded_count == 1

        async with db.session_factory() as session:
            crashed = (
                await session.execute(
                    select(ConnectorRunModel).where(ConnectorRunModel.id == crashed_run_id)
                )
            ).scalar_one()
            assert crashed.status == "failed"
            assert crashed.finished_at is not None
            assert any(e.get("code") == "worker_interrupted" for e in crashed.errors_json)

            refreshed_src = (
                await session.execute(
                    select(EventSourceModel).where(EventSourceModel.id == source_id)
                )
            ).scalar_one()
            assert refreshed_src.poll_lease_owner is None
            assert refreshed_src.poll_lease_expires_at is None
            assert refreshed_src.next_poll_at is not None
            assert refreshed_src.next_poll_at > datetime.now(UTC) + timedelta(seconds=120)

            events = (
                (await session.execute(select(EventModel).where(EventModel.tenant_id == tenant_id)))
                .scalars()
                .all()
            )
            assert len(events) == 1
            assert events[0].duplicate_count >= 1
    finally:
        await db.dispose()
