"""Scheduled connector polling worker with lease claiming and crash recovery.

Usage:
    python -m tradeshock_api.poll_sources [--once] [--interval-seconds 30]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import socket
import sys
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import and_, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from tradeshock_api.services_connectors import sync_source_now
from tradeshock_api.services_dispatch import recover_stale_dispatches
from tradeshock_contracts.config import AppSettings, load_settings
from tradeshock_database.lifecycle_models import ConnectorRunModel, EventSourceModel
from tradeshock_database.repositories import AuditRepository
from tradeshock_database.session import create_database_handle

DEFAULT_LEASE_SECONDS = 300
DEFAULT_FETCH_LIMIT = 20
DEFAULT_MAX_SOURCES = 10


@dataclass(frozen=True, slots=True)
class ClaimedSource:
    """Atomically leased source paired with its scheduled running connector run."""

    source_id: UUID
    tenant_id: UUID
    run_id: UUID
    correlation_id: str


@dataclass(frozen=True, slots=True)
class PollCycleSummary:
    """Structured summary emitted after one scheduler pass."""

    worker_id: str
    recovered_run_ids: list[str]
    claimed_count: int
    succeeded_count: int
    failed_count: int
    recovered_dispatch_ids: list[str] = ()  # type: ignore[assignment]

    def as_dict(self) -> dict[str, object]:
        return {
            "worker_id": self.worker_id,
            "recovered_run_ids": self.recovered_run_ids,
            "recovered_dispatch_ids": list(self.recovered_dispatch_ids),
            "claimed_count": self.claimed_count,
            "succeeded_count": self.succeeded_count,
            "failed_count": self.failed_count,
        }


def default_worker_id() -> str:
    """Build a deterministic-format unique worker identifier for lease ownership."""
    return f"{socket.gethostname()}:{os.getpid()}:{uuid4().hex[:8]}"


def _is_postgresql(session: AsyncSession) -> bool:
    bind = session.get_bind()
    return bind is not None and bind.dialect.name == "postgresql"


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


async def recover_stale_runs(
    session: AsyncSession,
    *,
    now: datetime | None = None,
) -> list[UUID]:
    """Fail scheduled running runs whose worker lease expired and clear stale source leases."""
    current = now or datetime.now(UTC)
    stmt = (
        select(ConnectorRunModel, EventSourceModel)
        .join(EventSourceModel, EventSourceModel.id == ConnectorRunModel.source_id)
        .where(
            ConnectorRunModel.status == "running",
            ConnectorRunModel.trigger_mode == "scheduled",
            or_(
                EventSourceModel.poll_lease_expires_at.is_(None),
                EventSourceModel.poll_lease_expires_at <= current,
            ),
        )
    )
    if _is_postgresql(session):
        stmt = stmt.with_for_update(of=EventSourceModel, skip_locked=True)

    pairs = (await session.execute(stmt)).all()
    recovered: list[UUID] = []
    audit = AuditRepository(session)
    for run, source in pairs:
        prior_owner = source.poll_lease_owner
        prior_expiry = _as_utc(source.poll_lease_expires_at)
        err_entry = {
            "code": "worker_interrupted",
            "message": "Worker lease expired before scheduled run completed.",
            "lease_owner": prior_owner,
            "lease_expired_at": prior_expiry.isoformat() if prior_expiry else None,
            "recovered_at": current.isoformat(),
        }
        run.status = "failed"
        run.error_count = max(run.error_count, 1)
        run.errors_json = [*list(run.errors_json), err_entry]
        run.finished_at = current

        source.poll_lease_owner = None
        source.poll_lease_expires_at = None
        source.status = "degraded"
        source.last_error = err_entry["message"]
        source.consecutive_failures = (source.consecutive_failures or 0) + 1

        await audit.record(
            event_type="source.run_recovered",
            outcome="failure",
            correlation_id=run.correlation_id,
            tenant_id=run.tenant_id,
            metadata={
                "source_id": str(source.id),
                "run_id": str(run.id),
                "lease_owner": prior_owner,
                "reason": "worker_interrupted",
            },
        )
        recovered.append(run.id)

    # Also release orphaned expired leases where no running scheduled run exists.
    expired_stmt = select(EventSourceModel).where(
        EventSourceModel.poll_lease_expires_at.is_not(None),
        EventSourceModel.poll_lease_expires_at <= current,
    )
    if _is_postgresql(session):
        expired_stmt = expired_stmt.with_for_update(skip_locked=True)
    for source in (await session.execute(expired_stmt)).scalars().all():
        source.poll_lease_owner = None
        source.poll_lease_expires_at = None

    await session.commit()
    return recovered


async def claim_due_sources(
    session: AsyncSession,
    *,
    worker_id: str,
    now: datetime | None = None,
    lease_seconds: int = DEFAULT_LEASE_SECONDS,
    max_sources: int = DEFAULT_MAX_SOURCES,
) -> list[ClaimedSource]:
    """Claim due sources atomically, stamp leases, and insert scheduled running runs."""
    current = now or datetime.now(UTC)
    lease_expires = current + timedelta(seconds=lease_seconds)

    stmt = (
        select(EventSourceModel)
        .where(
            EventSourceModel.poll_interval_seconds.is_not(None),
            EventSourceModel.poll_interval_seconds > 0,
            EventSourceModel.source_type != "manual",
            or_(
                EventSourceModel.next_poll_at.is_(None),
                EventSourceModel.next_poll_at <= current,
            ),
            or_(
                EventSourceModel.poll_lease_expires_at.is_(None),
                EventSourceModel.poll_lease_expires_at <= current,
            ),
        )
        .order_by(EventSourceModel.next_poll_at.asc().nulls_first(), EventSourceModel.created_at)
        .limit(max_sources)
    )
    if _is_postgresql(session):
        stmt = stmt.with_for_update(skip_locked=True)

    sources = list((await session.execute(stmt)).scalars().all())
    claimed: list[ClaimedSource] = []
    for source in sources:
        corr_id = f"sched-{uuid4()}"
        source.poll_lease_owner = worker_id
        source.poll_lease_expires_at = lease_expires
        run = ConnectorRunModel(
            id=uuid4(),
            tenant_id=source.tenant_id,
            source_id=source.id,
            status="running",
            trigger_mode="scheduled",
            correlation_id=corr_id,
            started_at=current,
        )
        session.add(run)
        claimed.append(
            ClaimedSource(
                source_id=source.id,
                tenant_id=source.tenant_id,
                run_id=run.id,
                correlation_id=corr_id,
            )
        )

    await session.commit()
    return claimed


async def run_poll_cycle(
    settings: AppSettings,
    *,
    worker_id: str | None = None,
    now: datetime | None = None,
    lease_seconds: int = DEFAULT_LEASE_SECONDS,
    max_sources: int = DEFAULT_MAX_SOURCES,
    limit: int = DEFAULT_FETCH_LIMIT,
) -> PollCycleSummary:
    """Execute one recovery + lease-claim + sync pass across due sources."""
    active_worker_id = worker_id or default_worker_id()
    handle = create_database_handle(
        settings.async_database_url,
        connect_timeout_seconds=settings.db_connect_timeout_seconds,
    )
    try:
        async with handle.session_factory() as session:
            recovered_ids = await recover_stale_runs(session, now=now)
        recovered_dispatch_ids: list[UUID] = []
        if settings.action_dispatch_enabled and settings.action_receiver_base_url:
            async with handle.session_factory() as session:
                recovered_dispatch_ids = await recover_stale_dispatches(
                    session, settings, now=now, worker_id=active_worker_id
                )
        async with handle.session_factory() as session:
            claimed = await claim_due_sources(
                session,
                worker_id=active_worker_id,
                now=now,
                lease_seconds=lease_seconds,
                max_sources=max_sources,
            )

        succeeded = 0
        failed = 0
        for item in claimed:
            async with handle.session_factory() as session:
                if _is_postgresql(session):
                    await session.execute(
                        text("SELECT set_config('app.current_tenant_id', :tid, true)"),
                        {"tid": str(item.tenant_id)},
                    )
                source = (
                    await session.execute(
                        select(EventSourceModel).where(
                            and_(
                                EventSourceModel.id == item.source_id,
                                EventSourceModel.tenant_id == item.tenant_id,
                            )
                        )
                    )
                ).scalar_one_or_none()
                run = (
                    await session.execute(
                        select(ConnectorRunModel).where(
                            and_(
                                ConnectorRunModel.id == item.run_id,
                                ConnectorRunModel.tenant_id == item.tenant_id,
                            )
                        )
                    )
                ).scalar_one_or_none()
                if source is None or run is None:
                    continue
                outcome = await sync_source_now(
                    session,
                    item.tenant_id,
                    source,
                    limit=limit,
                    correlation_id=item.correlation_id,
                    trigger_mode="scheduled",
                    timeout_seconds=settings.external_http_timeout_seconds,
                    existing_run=run,
                    advance_schedule=True,
                    clear_lease=True,
                )
                if outcome.run.status == "failed":
                    failed += 1
                else:
                    succeeded += 1

        return PollCycleSummary(
            worker_id=active_worker_id,
            recovered_run_ids=[str(rid) for rid in recovered_ids],
            claimed_count=len(claimed),
            succeeded_count=succeeded,
            failed_count=failed,
            recovered_dispatch_ids=[str(did) for did in recovered_dispatch_ids],
        )
    finally:
        await handle.dispose()


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Poll due TradeShock event sources with lease claiming and crash recovery."
    )
    parser.add_argument("--once", action="store_true", help="Run one polling cycle and exit.")
    parser.add_argument("--interval-seconds", type=float, default=30.0)
    parser.add_argument("--lease-seconds", type=int, default=DEFAULT_LEASE_SECONDS)
    parser.add_argument("--max-sources", type=int, default=DEFAULT_MAX_SOURCES)
    parser.add_argument("--limit", type=int, default=DEFAULT_FETCH_LIMIT)
    parser.add_argument("--worker-id", type=str, default=None)
    return parser.parse_args(argv)


async def _run_cli(args: argparse.Namespace) -> None:
    settings = load_settings()
    worker_id = args.worker_id or default_worker_id()
    while True:
        summary = await run_poll_cycle(
            settings,
            worker_id=worker_id,
            lease_seconds=args.lease_seconds,
            max_sources=args.max_sources,
            limit=args.limit,
        )
        sys.stdout.write(json.dumps(summary.as_dict(), sort_keys=True) + "\n")
        sys.stdout.flush()
        if args.once:
            return
        await asyncio.sleep(max(0.5, args.interval_seconds))


def main(argv: list[str] | None = None) -> None:
    args = _parse_args(argv)
    asyncio.run(_run_cli(args))


if __name__ == "__main__":
    main()
