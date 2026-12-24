"""Shared connector synchronization service used by API routes and the scheduler."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from tradeshock_api.connectors import fetch_source_records
from tradeshock_api.services_events import store_event_observation
from tradeshock_api.services_monitoring import evaluate_monitoring
from tradeshock_database.lifecycle_models import (
    ConnectorRunModel,
    EventModel,
    EventSourceModel,
)
from tradeshock_database.repositories import AuditRepository
from tradeshock_domain.connectors import RawEventRecord
from tradeshock_domain.events import compute_event_fingerprint
from tradeshock_domain.normalization import normalize_event
from tradeshock_domain.security import analyze_untrusted_text

_MAX_ERRORS_RECORDED = 50
_MAX_MONITORING_EVENTS = 10


@dataclass(frozen=True, slots=True)
class SyncOutcome:
    """Result of executing a single connector sync cycle."""

    source: EventSourceModel
    run: ConnectorRunModel
    events: list[EventModel]


def _clear_source_lease(source: EventSourceModel) -> None:
    source.poll_lease_owner = None
    source.poll_lease_expires_at = None


def _advance_source_schedule(source: EventSourceModel, finished: datetime) -> None:
    interval = source.poll_interval_seconds
    if interval is not None and interval > 0:
        source.next_poll_at = finished + timedelta(seconds=interval)


async def record_sync_failure(
    session: AsyncSession,
    tenant_id: UUID,
    source: EventSourceModel,
    run: ConnectorRunModel,
    *,
    error_message: str,
    correlation_id: str,
    actor_user_id: UUID | None = None,
    error_code: str = "fetch_failed",
    clear_lease: bool = False,
) -> SyncOutcome:
    """Persist a failed connector run without advancing the polling schedule."""
    message = error_message[:1000] or "Connector sync failed."
    finished = datetime.now(UTC)
    run.status = "failed"
    run.error_count = max(run.error_count, 1)
    run.errors_json = [{"code": error_code, "message": message}]
    run.finished_at = finished

    source.status = "degraded"
    source.last_error = message
    source.consecutive_failures = (source.consecutive_failures or 0) + 1
    if clear_lease:
        _clear_source_lease(source)

    await AuditRepository(session).record(
        event_type="source.sync_failed",
        outcome="failure",
        correlation_id=correlation_id,
        tenant_id=tenant_id,
        actor_user_id=actor_user_id,
        metadata={
            "source_id": str(source.id),
            "run_id": str(run.id),
            "trigger_mode": run.trigger_mode,
            "error": message,
        },
    )
    await session.commit()
    return SyncOutcome(source=source, run=run, events=[])


async def sync_records(
    session: AsyncSession,
    tenant_id: UUID,
    source: EventSourceModel,
    records: Sequence[RawEventRecord],
    *,
    run: ConnectorRunModel,
    correlation_id: str,
    actor_user_id: UUID | None = None,
    advance_schedule: bool = False,
    clear_lease: bool = False,
) -> SyncOutcome:
    """Normalize, corroborate, persist records, update run/source accounting, and monitor."""
    errors: list[dict[str, Any]] = []
    accepted_events: list[EventModel] = []
    duplicate_count = 0
    corroborated_ids: set[UUID] = set()

    for idx, record in enumerate(records):
        try:
            normalized = normalize_event(
                record.title,
                record.body,
                category=record.category,
                severity=record.severity,
                source_reliability=source.reliability_score,
                published_at=record.published_at,
                adapter=str(record.metadata.get("adapter", "connector")),
            )
            screen = analyze_untrusted_text(record.body)
            fingerprint = compute_event_fingerprint(
                normalized.normalized_title, normalized.normalized_body
            )
            extra_meta = {
                k: v
                for k, v in record.metadata.items()
                if isinstance(v, (str, int, float, bool)) or v is None
            }
            candidate = EventModel(
                id=uuid4(),
                tenant_id=tenant_id,
                source_id=source.id,
                title=normalized.normalized_title,
                body=normalized.normalized_body,
                sanitized_body=screen.sanitized_text,
                category=normalized.category,
                severity=normalized.severity,
                fingerprint=fingerprint,
                source_url=record.source_url,
                published_at=record.published_at,
                retrieved_at=datetime.now(UTC),
                countries=list(normalized.countries),
                port_codes=list(normalized.port_codes),
                keywords=list(normalized.keywords),
                prompt_injection_suspected=screen.injection_suspected,
                is_synthetic=bool(record.is_synthetic or source.is_synthetic),
                normalized_title=normalized.normalized_title,
                source_reliability=source.reliability_score,
                language=normalized.language,
                extraction_metadata={**normalized.extraction_metadata, **extra_meta},
                external_id=record.external_id,
            )
            canonical, created, deduplicated, added_observation = await store_event_observation(
                session, tenant_id, candidate
            )
            if added_observation and canonical.corroboration_status == "corroborated":
                corroborated_ids.add(canonical.id)
            if created:
                accepted_events.append(canonical)
            elif deduplicated:
                duplicate_count += 1
        except (ValueError, ValidationError, KeyError) as exc:
            if len(errors) < _MAX_ERRORS_RECORDED:
                errors.append({"code": "record_error", "index": idx, "message": str(exc)[:300]})

    finished = datetime.now(UTC)
    run.fetched_count = len(records)
    run.accepted_count = len(accepted_events)
    run.duplicate_count = duplicate_count
    run.corroborated_count = len(corroborated_ids)
    run.error_count = len(errors)
    run.errors_json = errors
    run.finished_at = finished
    if accepted_events and not errors:
        run.status = "succeeded"
    elif accepted_events and errors:
        run.status = "partial"
    elif errors and not accepted_events:
        run.status = "failed"
    else:
        run.status = "succeeded"

    source.last_polled_at = finished
    if run.status == "failed":
        source.status = "degraded"
        source.last_error = str(errors[0]["message"]) if errors else "Sync produced no events."
        source.consecutive_failures = (source.consecutive_failures or 0) + 1
    else:
        source.status = "active"
        source.last_error = None
        source.consecutive_failures = 0
        if advance_schedule:
            _advance_source_schedule(source, finished)

    if clear_lease:
        _clear_source_lease(source)

    await AuditRepository(session).record(
        event_type="source.synced",
        outcome="success" if run.status != "failed" else "failure",
        correlation_id=correlation_id,
        tenant_id=tenant_id,
        actor_user_id=actor_user_id,
        metadata={
            "source_id": str(source.id),
            "run_id": str(run.id),
            "trigger_mode": run.trigger_mode,
            "status": run.status,
            "fetched_count": run.fetched_count,
            "accepted_count": run.accepted_count,
            "duplicate_count": run.duplicate_count,
            "corroborated_count": run.corroborated_count,
            "error_count": run.error_count,
        },
    )
    for event in accepted_events[:_MAX_MONITORING_EVENTS]:
        await evaluate_monitoring(
            session,
            tenant_id,
            correlation_id=correlation_id,
            event=event,
            actor_user_id=actor_user_id,
        )
    await session.commit()
    return SyncOutcome(source=source, run=run, events=accepted_events)


async def sync_source_now(
    session: AsyncSession,
    tenant_id: UUID,
    source: EventSourceModel,
    *,
    limit: int = 20,
    correlation_id: str,
    actor_user_id: UUID | None = None,
    trigger_mode: str = "manual",
    timeout_seconds: float = 10.0,
    existing_run: ConnectorRunModel | None = None,
    advance_schedule: bool = False,
    clear_lease: bool = False,
) -> SyncOutcome:
    """Fetch records for ``source`` and execute full sync accounting via ``sync_records``."""
    prior_runs_query = select(func.count(ConnectorRunModel.id)).where(
        ConnectorRunModel.tenant_id == tenant_id,
        ConnectorRunModel.source_id == source.id,
    )
    if existing_run is not None:
        prior_runs_query = prior_runs_query.where(ConnectorRunModel.id != existing_run.id)
    prior_runs = int((await session.execute(prior_runs_query)).scalar_one())

    if existing_run is None:
        run = ConnectorRunModel(
            id=uuid4(),
            tenant_id=tenant_id,
            source_id=source.id,
            status="running",
            trigger_mode=trigger_mode,
            correlation_id=correlation_id,
            started_at=datetime.now(UTC),
        )
        session.add(run)
        await session.commit()
    else:
        run = existing_run

    try:
        records = await fetch_source_records(
            source,
            limit=limit,
            sequence=prior_runs,
            timeout_seconds=timeout_seconds,
        )
    except Exception as exc:
        message = str(exc)[:1000] or type(exc).__name__
        return await record_sync_failure(
            session,
            tenant_id,
            source,
            run,
            error_message=message,
            correlation_id=correlation_id,
            actor_user_id=actor_user_id,
            clear_lease=clear_lease,
        )

    return await sync_records(
        session,
        tenant_id,
        source,
        records,
        run=run,
        correlation_id=correlation_id,
        actor_user_id=actor_user_id,
        advance_schedule=advance_schedule,
        clear_lease=clear_lease,
    )
