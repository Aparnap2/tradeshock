"""Unit tests for M4 shared connector sync service, lease claiming, and stale-run recovery."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import patch
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from tests.unit.db_helpers import make_sqlite_test_db

from tradeshock_api.poll_sources import (
    PollCycleSummary,
    _parse_args,
    claim_due_sources,
    recover_stale_runs,
    run_poll_cycle,
)
from tradeshock_api.services_connectors import record_sync_failure, sync_records
from tradeshock_contracts.config import AppSettings, Environment
from tradeshock_database.lifecycle_models import (
    ConnectorRunModel,
    EventCorroborationModel,
    EventModel,
    EventSourceModel,
)
from tradeshock_database.models import AuditEventModel, TenantModel
from tradeshock_database.session import DatabaseHandle
from tradeshock_domain.connectors import RawEventRecord


async def _seed_tenant(session: AsyncSession, slug: str = "sched-unit") -> TenantModel:
    tenant = TenantModel(id=uuid4(), name="Sched Unit", slug=f"{slug}-{uuid4().hex[:6]}")
    session.add(tenant)
    await session.flush()
    return tenant


async def test_claim_due_sources_respects_interval_manual_and_active_lease() -> None:
    db = await make_sqlite_test_db()
    now = datetime(2026, 12, 24, 12, 0, tzinfo=UTC)
    try:
        async with db.session_factory() as session:
            tenant = await _seed_tenant(session)
            due_null = EventSourceModel(
                id=uuid4(),
                tenant_id=tenant.id,
                name="due-never-polled",
                source_type="synthetic",
                poll_interval_seconds=60,
                next_poll_at=None,
                is_synthetic=True,
            )
            due_past = EventSourceModel(
                id=uuid4(),
                tenant_id=tenant.id,
                name="due-past",
                source_type="synthetic",
                poll_interval_seconds=120,
                next_poll_at=now - timedelta(seconds=10),
                is_synthetic=True,
            )
            future_src = EventSourceModel(
                id=uuid4(),
                tenant_id=tenant.id,
                name="future-source",
                source_type="synthetic",
                poll_interval_seconds=60,
                next_poll_at=now + timedelta(seconds=300),
                is_synthetic=True,
            )
            active_lease = EventSourceModel(
                id=uuid4(),
                tenant_id=tenant.id,
                name="actively-leased",
                source_type="synthetic",
                poll_interval_seconds=60,
                next_poll_at=now - timedelta(seconds=5),
                poll_lease_owner="other-worker",
                poll_lease_expires_at=now + timedelta(seconds=120),
                is_synthetic=True,
            )
            manual_src = EventSourceModel(
                id=uuid4(),
                tenant_id=tenant.id,
                name="manual-source",
                source_type="manual",
                poll_interval_seconds=60,
                next_poll_at=None,
                is_synthetic=True,
            )
            unscheduled = EventSourceModel(
                id=uuid4(),
                tenant_id=tenant.id,
                name="unscheduled",
                source_type="synthetic",
                poll_interval_seconds=None,
                is_synthetic=True,
            )
            session.add_all([due_null, due_past, future_src, active_lease, manual_src, unscheduled])
            await session.commit()

            claimed = await claim_due_sources(
                session,
                worker_id="worker-a",
                now=now,
                lease_seconds=180,
                max_sources=10,
            )
            assert {c.source_id for c in claimed} == {due_null.id, due_past.id}

            second = await claim_due_sources(
                session,
                worker_id="worker-b",
                now=now,
                lease_seconds=180,
                max_sources=10,
            )
            assert second == []

            runs = (
                (
                    await session.execute(
                        select(ConnectorRunModel).where(ConnectorRunModel.tenant_id == tenant.id)
                    )
                )
                .scalars()
                .all()
            )
            assert len(runs) == 2
            assert all(r.status == "running" and r.trigger_mode == "scheduled" for r in runs)
    finally:
        await db.dispose()


async def test_sync_records_advances_schedule_clears_lease_and_corroborates() -> None:
    db = await make_sqlite_test_db()
    before = datetime.now(UTC)
    now = before
    try:
        async with db.session_factory() as session:
            tenant = await _seed_tenant(session)
            source = EventSourceModel(
                id=uuid4(),
                tenant_id=tenant.id,
                name="corrob-feed",
                source_type="http_json",
                reliability_score=Decimal("0.60"),
                poll_interval_seconds=300,
                next_poll_at=now - timedelta(seconds=30),
                poll_lease_owner="worker-a",
                poll_lease_expires_at=now + timedelta(seconds=300),
                is_synthetic=True,
            )
            run = ConnectorRunModel(
                id=uuid4(),
                tenant_id=tenant.id,
                source_id=source.id,
                status="running",
                trigger_mode="scheduled",
                correlation_id="cid-sched-1",
                started_at=now,
            )
            session.add_all([source, run])
            await session.commit()

            records = [
                RawEventRecord(
                    external_id="e1",
                    title="Kaohsiung port shutdown disrupts TWKHH cargo",
                    body=(
                        "Synthetic fixture: berth closure at Kaohsiung port in Taiwan "
                        "blocks outbound container shipments."
                    ),
                    source_url="https://www.reuters.com/world/twkhh-shutdown",
                    severity="high",
                    published_at=now,
                    is_synthetic=True,
                ),
                RawEventRecord(
                    external_id="e2",
                    title="Taiwan Kaohsiung port closes berths halting cargo shipments",
                    body=(
                        "Synthetic fixture: berth closure at Kaohsiung port in Taiwan "
                        "halted outbound container cargo shipments."
                    ),
                    source_url="https://apnews.com/article/twkhh-shutdown",
                    severity="high",
                    published_at=now,
                    is_synthetic=True,
                ),
            ]
            outcome = await sync_records(
                session,
                tenant.id,
                source,
                records,
                run=run,
                correlation_id="cid-sched-1",
                advance_schedule=True,
                clear_lease=True,
            )
            assert outcome.run.status == "succeeded"
            assert outcome.run.accepted_count == 1
            assert outcome.run.duplicate_count == 1
            assert outcome.run.corroborated_count == 1
            assert source.poll_lease_owner is None
            assert source.poll_lease_expires_at is None
            assert source.next_poll_at is not None
            next_poll = (
                source.next_poll_at.replace(tzinfo=UTC)
                if source.next_poll_at.tzinfo is None
                else source.next_poll_at
            )
            assert next_poll >= now + timedelta(seconds=299)

            corrobs = (
                (
                    await session.execute(
                        select(EventCorroborationModel).where(
                            EventCorroborationModel.tenant_id == tenant.id
                        )
                    )
                )
                .scalars()
                .all()
            )
            assert len(corrobs) == 2
    finally:
        await db.dispose()


async def test_sync_failure_leaves_schedule_unchanged() -> None:
    db = await make_sqlite_test_db()
    prior_due = datetime(2026, 12, 24, 11, 55, tzinfo=UTC)
    try:
        async with db.session_factory() as session:
            tenant = await _seed_tenant(session)
            source = EventSourceModel(
                id=uuid4(),
                tenant_id=tenant.id,
                name="flaky-feed",
                source_type="http_json",
                poll_interval_seconds=600,
                next_poll_at=prior_due,
                poll_lease_owner="worker-a",
                poll_lease_expires_at=prior_due + timedelta(minutes=10),
                is_synthetic=True,
            )
            run = ConnectorRunModel(
                id=uuid4(),
                tenant_id=tenant.id,
                source_id=source.id,
                status="running",
                trigger_mode="scheduled",
                correlation_id="cid-fail-1",
                started_at=prior_due,
            )
            session.add_all([source, run])
            await session.commit()

            outcome = await record_sync_failure(
                session,
                tenant.id,
                source,
                run,
                error_message="HTTP 503 upstream",
                correlation_id="cid-fail-1",
                clear_lease=True,
            )
            assert outcome.run.status == "failed"
            assert outcome.run.error_count == 1
            assert source.status == "degraded"
            assert source.consecutive_failures == 1
            assert source.poll_lease_owner is None
            assert source.poll_lease_expires_at is None
            observed_due = (
                source.next_poll_at.replace(tzinfo=UTC)
                if source.next_poll_at and source.next_poll_at.tzinfo is None
                else source.next_poll_at
            )
            assert observed_due == prior_due
    finally:
        await db.dispose()


async def test_recover_stale_runs_preserves_active_and_manual_runs() -> None:
    db = await make_sqlite_test_db()
    now = datetime(2026, 12, 24, 12, 0, tzinfo=UTC)
    try:
        async with db.session_factory() as session:
            tenant = await _seed_tenant(session)
            stale_src = EventSourceModel(
                id=uuid4(),
                tenant_id=tenant.id,
                name="stale-src",
                source_type="synthetic",
                poll_interval_seconds=60,
                poll_lease_owner="dead-worker",
                poll_lease_expires_at=now - timedelta(seconds=15),
                is_synthetic=True,
            )
            stale_run = ConnectorRunModel(
                id=uuid4(),
                tenant_id=tenant.id,
                source_id=stale_src.id,
                status="running",
                trigger_mode="scheduled",
                correlation_id="cid-stale",
                started_at=now - timedelta(minutes=10),
            )
            active_src = EventSourceModel(
                id=uuid4(),
                tenant_id=tenant.id,
                name="active-src",
                source_type="synthetic",
                poll_interval_seconds=60,
                poll_lease_owner="live-worker",
                poll_lease_expires_at=now + timedelta(seconds=120),
                is_synthetic=True,
            )
            active_run = ConnectorRunModel(
                id=uuid4(),
                tenant_id=tenant.id,
                source_id=active_src.id,
                status="running",
                trigger_mode="scheduled",
                correlation_id="cid-active",
                started_at=now - timedelta(seconds=5),
            )
            manual_src = EventSourceModel(
                id=uuid4(),
                tenant_id=tenant.id,
                name="manual-src",
                source_type="synthetic",
                poll_interval_seconds=None,
                is_synthetic=True,
            )
            manual_run = ConnectorRunModel(
                id=uuid4(),
                tenant_id=tenant.id,
                source_id=manual_src.id,
                status="running",
                trigger_mode="manual",
                correlation_id="cid-manual",
                started_at=now - timedelta(seconds=2),
            )
            session.add_all([stale_src, stale_run, active_src, active_run, manual_src, manual_run])
            await session.commit()

            recovered = await recover_stale_runs(session, now=now)
            assert recovered == [stale_run.id]

            await session.refresh(stale_run)
            await session.refresh(stale_src)
            await session.refresh(active_run)
            await session.refresh(manual_run)

            assert stale_run.status == "failed"
            assert stale_run.finished_at is not None
            assert stale_run.errors_json[0]["code"] == "worker_interrupted"
            assert stale_src.poll_lease_owner is None
            assert stale_src.poll_lease_expires_at is None
            assert active_run.status == "running"
            assert manual_run.status == "running"

            audits = (
                (
                    await session.execute(
                        select(AuditEventModel).where(
                            AuditEventModel.event_type == "source.run_recovered"
                        )
                    )
                )
                .scalars()
                .all()
            )
            assert len(audits) == 1
    finally:
        await db.dispose()


async def test_sync_records_partial_and_all_invalid_records() -> None:
    db = await make_sqlite_test_db()
    prior_due = datetime(2026, 12, 24, 11, 50, tzinfo=UTC)
    try:
        async with db.session_factory() as session:
            tenant = await _seed_tenant(session)
            src = EventSourceModel(
                id=uuid4(),
                tenant_id=tenant.id,
                name="mixed-src",
                source_type="http_json",
                poll_interval_seconds=120,
                next_poll_at=prior_due,
                is_synthetic=True,
            )
            run_bad = ConnectorRunModel(
                id=uuid4(),
                tenant_id=tenant.id,
                source_id=src.id,
                status="running",
                trigger_mode="scheduled",
                correlation_id="cid-bad",
                started_at=prior_due,
            )
            session.add_all([src, run_bad])
            await session.commit()

            # Force normalize_event failure for blank titles to exercise failed/partial accounting.
            from tradeshock_api import services_connectors

            orig_norm = services_connectors.normalize_event

            def _strict_norm(title: str, *args: object, **kwargs: object) -> object:
                if not title.strip():
                    raise ValueError("title must not be empty")
                return orig_norm(title, *args, **kwargs)  # type: ignore[arg-type]

            with patch.object(services_connectors, "normalize_event", side_effect=_strict_norm):
                bad_outcome = await sync_records(
                    session,
                    tenant.id,
                    src,
                    [RawEventRecord(external_id="x1", title="   ", body="body", is_synthetic=True)],
                    run=run_bad,
                    correlation_id="cid-bad",
                    advance_schedule=True,
                )
            assert bad_outcome.run.status == "failed"
            assert bad_outcome.run.error_count == 1
            observed = (
                src.next_poll_at.replace(tzinfo=UTC)
                if src.next_poll_at and src.next_poll_at.tzinfo is None
                else src.next_poll_at
            )
            assert observed == prior_due

            run_partial = ConnectorRunModel(
                id=uuid4(),
                tenant_id=tenant.id,
                source_id=src.id,
                status="running",
                trigger_mode="scheduled",
                correlation_id="cid-partial",
                started_at=prior_due,
            )
            session.add(run_partial)
            await session.commit()
            with patch.object(services_connectors, "normalize_event", side_effect=_strict_norm):
                partial_outcome = await sync_records(
                    session,
                    tenant.id,
                    src,
                    [
                        RawEventRecord(
                            external_id="ok1",
                            title="Synthetic: Valid logistics alert",
                            body="Synthetic fixture: port slowdown at TWKHH.",
                            is_synthetic=True,
                        ),
                        RawEventRecord(external_id="x2", title="", body="bad", is_synthetic=True),
                    ],
                    run=run_partial,
                    correlation_id="cid-partial",
                    advance_schedule=True,
                )
            assert partial_outcome.run.status == "partial"
            assert partial_outcome.run.accepted_count == 1
            assert partial_outcome.run.error_count == 1
    finally:
        await db.dispose()


class _NonDisposingHandle:
    """Wrap DatabaseHandle so run_poll_cycle doesn't close the shared in-memory test DB."""

    def __init__(self, inner: DatabaseHandle) -> None:
        self.engine = inner.engine
        self.session_factory = inner.session_factory

    async def dispose(self) -> None:
        return None


async def test_run_poll_cycle_and_cli_arg_parsing() -> None:
    db = await make_sqlite_test_db()
    try:
        async with db.session_factory() as session:
            tenant = await _seed_tenant(session)
            src = EventSourceModel(
                id=uuid4(),
                tenant_id=tenant.id,
                name="cycle-synthetic",
                source_type="synthetic",
                poll_interval_seconds=60,
                next_poll_at=None,
                is_synthetic=True,
            )
            session.add(src)
            await session.commit()

        settings = AppSettings(
            _env_file=None,  # type: ignore[call-arg]
            environment=Environment.TEST,
            database_url="sqlite+aiosqlite:///:memory:",
            session_secret="sched-test-secret-minimum-32-characters-000000",  # type: ignore[arg-type]
        )
        with patch(
            "tradeshock_api.poll_sources.create_database_handle",
            return_value=_NonDisposingHandle(db),
        ):
            summary = await run_poll_cycle(settings, worker_id="unit-worker", limit=2)

        assert isinstance(summary, PollCycleSummary)
        assert summary.claimed_count == 1
        assert summary.succeeded_count == 1
        assert summary.failed_count == 0
        assert summary.as_dict()["worker_id"] == "unit-worker"

        args = _parse_args(["--once", "--interval-seconds", "15", "--lease-seconds", "90"])
        assert args.once is True
        assert args.interval_seconds == pytest.approx(15.0)
        assert args.lease_seconds == 90

        async with db.session_factory() as session:
            events = (await session.execute(select(EventModel))).scalars().all()
            assert len(events) == 2
    finally:
        await db.dispose()
