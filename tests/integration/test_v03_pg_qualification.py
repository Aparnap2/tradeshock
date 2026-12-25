"""Release qualification PG16 tests: accelerated soak w/ crash recovery & pool saturation."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from tradeshock_api.poll_sources import run_poll_cycle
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
        session_secret="pg-qual-secret-minimum-32-characters-0000000000",  # type: ignore[arg-type]
        db_connect_timeout_seconds=5.0,
    )


async def test_pg_accelerated_soak_6_cycles_with_injected_crash() -> None:
    """Accelerated multi-cycle soak (NOT a 72h wall-clock soak) verifying recovery & idempotency."""
    cfg = _pg_settings()
    db = create_database_handle(cfg.async_database_url, connect_timeout_seconds=5.0)
    fixed_record = RawEventRecord(
        external_id="soak-fixed-1",
        title="Synthetic: Red Sea shipping diversion extends transit",
        body="Synthetic validation record for accelerated scheduler soak testing.",
        source_url="https://example.org/soak/red-sea-1",
        category="logistics",
        severity="high",
        published_at=datetime(2026, 12, 24, 6, 0, tzinfo=UTC),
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
            tenant = TenantModel(id=uuid4(), name="PG Soak", slug=f"pg-soak-{uuid4().hex[:8]}")
            session.add(tenant)
            await session.flush()
            source = EventSourceModel(
                id=uuid4(),
                tenant_id=tenant.id,
                name="soak-source",
                source_type="synthetic",
                poll_interval_seconds=60,
                next_poll_at=datetime.now(UTC) - timedelta(seconds=10),
                is_synthetic=True,
            )
            session.add(source)
            await session.commit()
            tenant_id, source_id = tenant.id, source.id

        with patch(
            "tradeshock_api.services_connectors.fetch_source_records",
            new=AsyncMock(return_value=[fixed_record]),
        ):
            total_recovered = 0
            for cycle in range(6):
                # Force source due for each accelerated cycle; inject crash on cycle 3.
                async with db.session_factory() as session:
                    src = (
                        await session.execute(
                            select(EventSourceModel).where(EventSourceModel.id == source_id)
                        )
                    ).scalar_one()
                    past = datetime.now(UTC) - timedelta(seconds=15)
                    src.next_poll_at = past
                    if cycle == 3:
                        src.poll_lease_owner = "sigkilled-worker"
                        src.poll_lease_expires_at = past
                        session.add(
                            ConnectorRunModel(
                                id=uuid4(),
                                tenant_id=tenant_id,
                                source_id=source_id,
                                status="running",
                                trigger_mode="scheduled",
                                correlation_id="cid-soak-crash",
                                started_at=past - timedelta(minutes=2),
                            )
                        )
                    await session.commit()

                summary = await run_poll_cycle(cfg, worker_id=f"soak-w-{cycle}")
                assert summary.claimed_count == 1
                assert summary.succeeded_count == 1
                total_recovered += len(summary.recovered_run_ids)

        assert total_recovered == 1
        async with db.session_factory() as session:
            events = (
                (await session.execute(select(EventModel).where(EventModel.tenant_id == tenant_id)))
                .scalars()
                .all()
            )
            src = (
                await session.execute(
                    select(EventSourceModel).where(EventSourceModel.id == source_id)
                )
            ).scalar_one()
        assert len(events) == 1
        assert events[0].duplicate_count == 5
        assert src.poll_lease_owner is None
        assert src.poll_lease_expires_at is None
    finally:
        await db.dispose()


async def test_pg_connection_pool_saturation_recovers_cleanly() -> None:
    """Saturate a tiny pool (size=2, overflow=0) and verify subsequent queries succeed cleanly."""
    assert PG_URL is not None
    engine = create_async_engine(
        PG_URL,
        pool_size=2,
        max_overflow=0,
        pool_timeout=1.0,
    )
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:

        async def _hold_query(delay: float) -> int:
            async with factory() as s:
                res = await s.execute(text("SELECT 1"))
                await asyncio.sleep(delay)
                return int(res.scalar_one())

        results = await asyncio.gather(
            _hold_query(0.15),
            _hold_query(0.15),
            _hold_query(0.05),
            _hold_query(0.05),
            return_exceptions=True,
        )
        ok_count = sum(1 for r in results if r == 1)
        assert ok_count == 4

        # Verify pool stays healthy after burst.
        async with factory() as s:
            assert int((await s.execute(text("SELECT 42"))).scalar_one()) == 42
    finally:
        await engine.dispose()
