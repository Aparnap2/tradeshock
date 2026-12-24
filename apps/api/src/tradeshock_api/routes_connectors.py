"""v0.2 connector sync routes and event intelligence detail endpoints."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query, status
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from tradeshock_api.connectors import fetch_source_records
from tradeshock_api.deps import get_auth_context, get_db_session, get_settings, require_min_role
from tradeshock_api.serializers import (
    connector_run_to_response,
    corroboration_to_response,
    event_to_response,
    source_to_response,
)
from tradeshock_api.services_events import (
    list_event_corroborations,
    store_event_observation,
)
from tradeshock_api.services_monitoring import evaluate_monitoring
from tradeshock_contracts.config import AppSettings
from tradeshock_contracts.intelligence import (
    ConnectorRunResponse,
    EventDetailResponse,
    RelatedEventResponse,
    SourceSyncRequest,
    SourceSyncResponse,
)
from tradeshock_contracts.lifecycle import EventCorroborationResponse
from tradeshock_database.lifecycle_models import (
    ConnectorRunModel,
    EventModel,
    EventSourceModel,
)
from tradeshock_database.repositories import AuditRepository
from tradeshock_domain.auth import AuthContext, Role
from tradeshock_domain.events import compute_event_fingerprint
from tradeshock_domain.normalization import (
    RelatedEventCandidate,
    find_related_events,
    normalize_event,
)
from tradeshock_domain.security import analyze_untrusted_text

router = APIRouter(prefix="/api/v1", tags=["connectors"])


@router.post(
    "/sources/{source_id}/sync",
    response_model=SourceSyncResponse,
    status_code=status.HTTP_200_OK,
)
async def sync_source(
    source_id: UUID,
    body: SourceSyncRequest,
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ANALYST))],
    settings: Annotated[AppSettings, Depends(get_settings)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> SourceSyncResponse:
    source = (
        await session.execute(
            select(EventSourceModel).where(
                EventSourceModel.id == source_id,
                EventSourceModel.tenant_id == ctx.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if source is None:
        from tradeshock_domain.errors import NotFoundError

        raise NotFoundError("Event source not found.")

    prior_runs = (
        await session.execute(
            select(func.count(ConnectorRunModel.id)).where(
                ConnectorRunModel.tenant_id == ctx.tenant_id,
                ConnectorRunModel.source_id == source.id,
            )
        )
    ).scalar_one()
    now = datetime.now(UTC)
    run = ConnectorRunModel(
        id=uuid4(),
        tenant_id=ctx.tenant_id,
        source_id=source.id,
        status="running",
        correlation_id=ctx.correlation_id,
        started_at=now,
    )
    session.add(run)
    await session.commit()

    try:
        records = await fetch_source_records(
            source,
            limit=body.limit,
            sequence=int(prior_runs),
            timeout_seconds=settings.external_http_timeout_seconds,
        )
    except Exception as exc:
        message = str(exc)[:1000] or type(exc).__name__
        run.status = "failed"
        run.error_count = 1
        run.errors_json = [{"code": "fetch_failed", "message": message}]
        run.finished_at = datetime.now(UTC)
        source.status = "degraded"
        source.last_error = message
        source.consecutive_failures = (source.consecutive_failures or 0) + 1
        await AuditRepository(session).record(
            event_type="source.sync_failed",
            outcome="failure",
            correlation_id=ctx.correlation_id,
            tenant_id=ctx.tenant_id,
            actor_user_id=ctx.user_id,
            metadata={"source_id": str(source.id), "error": message},
        )
        await session.commit()
        return SourceSyncResponse(
            source=source_to_response(source),
            run=connector_run_to_response(run),
            events=[],
        )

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
                tenant_id=ctx.tenant_id,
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
                session, ctx.tenant_id, candidate
            )
            if added_observation and canonical.corroboration_status == "corroborated":
                corroborated_ids.add(canonical.id)
            if created:
                accepted_events.append(canonical)
            elif deduplicated:
                duplicate_count += 1
        except (ValueError, ValidationError, KeyError) as exc:
            if len(errors) < 50:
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

    await AuditRepository(session).record(
        event_type="source.synced",
        outcome="success" if run.status != "failed" else "failure",
        correlation_id=ctx.correlation_id,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user_id,
        metadata={
            "source_id": str(source.id),
            "status": run.status,
            "fetched_count": run.fetched_count,
            "accepted_count": run.accepted_count,
            "duplicate_count": run.duplicate_count,
            "corroborated_count": run.corroborated_count,
            "error_count": run.error_count,
        },
    )
    # Trigger proactive monitoring for newly accepted events (bounded).
    for event in accepted_events[:10]:
        await evaluate_monitoring(
            session,
            ctx.tenant_id,
            correlation_id=ctx.correlation_id,
            event=event,
            actor_user_id=ctx.user_id,
        )
    await session.commit()
    return SourceSyncResponse(
        source=source_to_response(source),
        run=connector_run_to_response(run),
        events=[event_to_response(e) for e in accepted_events],
    )


@router.get("/sources/{source_id}/runs", response_model=list[ConnectorRunResponse])
async def list_source_runs(
    source_id: UUID,
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
) -> list[ConnectorRunResponse]:
    owned = (
        await session.execute(
            select(EventSourceModel.id).where(
                EventSourceModel.id == source_id,
                EventSourceModel.tenant_id == ctx.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if owned is None:
        from tradeshock_domain.errors import NotFoundError

        raise NotFoundError("Event source not found.")
    runs = (
        (
            await session.execute(
                select(ConnectorRunModel)
                .where(
                    ConnectorRunModel.tenant_id == ctx.tenant_id,
                    ConnectorRunModel.source_id == source_id,
                )
                .order_by(ConnectorRunModel.started_at.desc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    return [connector_run_to_response(r) for r in runs]


async def _related_for_event(
    session: AsyncSession, tenant_id: UUID, event: EventModel, *, limit: int = 5
) -> list[RelatedEventResponse]:
    others = (
        (
            await session.execute(
                select(EventModel)
                .where(
                    EventModel.tenant_id == tenant_id,
                    EventModel.id != event.id,
                )
                .order_by(EventModel.retrieved_at.desc())
                .limit(200)
            )
        )
        .scalars()
        .all()
    )
    target = RelatedEventCandidate(
        event_id=str(event.id),
        title=event.title,
        category=event.category,
        countries=tuple(event.countries),
        port_codes=tuple(event.port_codes),
        keywords=tuple(event.keywords),
        severity=event.severity,
        retrieved_at=event.retrieved_at,
    )
    candidates = [
        RelatedEventCandidate(
            event_id=str(o.id),
            title=o.title,
            category=o.category,
            countries=tuple(o.countries),
            port_codes=tuple(o.port_codes),
            keywords=tuple(o.keywords),
            severity=o.severity,
            retrieved_at=o.retrieved_at,
        )
        for o in others
    ]
    matches = find_related_events(target, candidates, limit=limit)
    title_by_id = {str(o.id): o.title for o in others}
    return [
        RelatedEventResponse(
            event_id=UUID(m.event_id),
            title=title_by_id.get(m.event_id, m.title),
            category=m.category,
            severity=m.severity,
            similarity=m.similarity,
            reasons=list(m.reasons),
            retrieved_at=m.retrieved_at,
        )
        for m in matches
    ]


@router.get("/events/{event_id}", response_model=EventDetailResponse)
async def get_event_detail(
    event_id: UUID,
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> EventDetailResponse:
    event = (
        await session.execute(
            select(EventModel).where(
                EventModel.id == event_id, EventModel.tenant_id == ctx.tenant_id
            )
        )
    ).scalar_one_or_none()
    if event is None:
        from tradeshock_domain.errors import NotFoundError

        raise NotFoundError("Event not found.")
    source_name: str | None = None
    if event.source_id is not None:
        source_name = (
            await session.execute(
                select(EventSourceModel.name).where(
                    EventSourceModel.id == event.source_id,
                    EventSourceModel.tenant_id == ctx.tenant_id,
                )
            )
        ).scalar_one_or_none()
    related = await _related_for_event(session, ctx.tenant_id, event)
    corroborations = await list_event_corroborations(session, ctx.tenant_id, event.id) or []
    return EventDetailResponse(
        event=event_to_response(event),
        sanitized_body=event.sanitized_body,
        normalized_title=event.normalized_title,
        language=event.language,
        source_reliability=event.source_reliability,
        external_id=event.external_id,
        extraction_metadata=dict(event.extraction_metadata),
        source_name=source_name,
        related_events=related,
        corroborations=[corroboration_to_response(c) for c in corroborations],
    )


@router.get("/events/{event_id}/corroborations", response_model=list[EventCorroborationResponse])
async def get_event_corroborations(
    event_id: UUID,
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[EventCorroborationResponse]:
    rows = await list_event_corroborations(session, ctx.tenant_id, event_id)
    if rows is None:
        from tradeshock_domain.errors import NotFoundError

        raise NotFoundError("Event not found.")
    return [corroboration_to_response(row) for row in rows]


@router.get("/events/{event_id}/related", response_model=list[RelatedEventResponse])
async def get_related_events(
    event_id: UUID,
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[RelatedEventResponse]:
    event = (
        await session.execute(
            select(EventModel).where(
                EventModel.id == event_id, EventModel.tenant_id == ctx.tenant_id
            )
        )
    ).scalar_one_or_none()
    if event is None:
        from tradeshock_domain.errors import NotFoundError

        raise NotFoundError("Event not found.")
    return await _related_for_event(session, ctx.tenant_id, event)
