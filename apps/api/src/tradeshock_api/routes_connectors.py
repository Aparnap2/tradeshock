"""v0.2 connector sync routes and event intelligence detail endpoints."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from tradeshock_api.deps import get_auth_context, get_db_session, get_settings, require_min_role
from tradeshock_api.serializers import (
    connector_run_to_response,
    corroboration_to_response,
    event_to_response,
    source_to_response,
)
from tradeshock_api.services_connectors import sync_source_now
from tradeshock_api.services_events import list_event_corroborations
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
from tradeshock_domain.auth import AuthContext, Role
from tradeshock_domain.normalization import RelatedEventCandidate, find_related_events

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

    outcome = await sync_source_now(
        session,
        ctx.tenant_id,
        source,
        limit=body.limit,
        correlation_id=ctx.correlation_id,
        actor_user_id=ctx.user_id,
        trigger_mode="manual",
        timeout_seconds=settings.external_http_timeout_seconds,
    )
    return SourceSyncResponse(
        source=source_to_response(outcome.source),
        run=connector_run_to_response(outcome.run),
        events=[event_to_response(e) for e in outcome.events],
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
