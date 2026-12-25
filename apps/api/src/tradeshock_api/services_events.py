"""Shared event observation intake with cross-source corroboration persistence."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from tradeshock_database.lifecycle_models import EventCorroborationModel, EventModel
from tradeshock_domain.corroboration import (
    DEFAULT_RELIABILITY,
    corroboration_score,
    corroboration_status,
    derive_source_key,
    near_duplicate_score,
    quantize_similarity,
)
from tradeshock_domain.normalization import coerce_reliability

_NEAR_DUPLICATE_CANDIDATE_LIMIT = 200


def _effective_reliability(event: EventModel) -> Decimal:
    return coerce_reliability(event.source_reliability) or DEFAULT_RELIABILITY


def _observed_at(event: EventModel) -> datetime:
    return event.published_at or event.retrieved_at or datetime.now(UTC)


async def _list_corroborations(
    session: AsyncSession, tenant_id: UUID, event_id: UUID
) -> list[EventCorroborationModel]:
    rows = (
        (
            await session.execute(
                select(EventCorroborationModel)
                .where(
                    EventCorroborationModel.tenant_id == tenant_id,
                    EventCorroborationModel.event_id == event_id,
                )
                .order_by(
                    EventCorroborationModel.created_at.asc(),
                    EventCorroborationModel.source_key.asc(),
                )
            )
        )
        .scalars()
        .all()
    )
    return list(rows)


async def _ensure_origin_corroboration(
    session: AsyncSession, tenant_id: UUID, event: EventModel
) -> None:
    existing = (
        await session.execute(
            select(EventCorroborationModel.id)
            .where(
                EventCorroborationModel.tenant_id == tenant_id,
                EventCorroborationModel.event_id == event.id,
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    if existing is not None:
        return
    source_key, source_domain = derive_source_key(
        source_url=event.source_url,
        source_id=event.source_id,
        title=event.title,
        body=event.body,
    )
    session.add(
        EventCorroborationModel(
            id=uuid4(),
            tenant_id=tenant_id,
            event_id=event.id,
            source_id=event.source_id,
            source_key=source_key,
            source_domain=source_domain,
            source_url=event.source_url,
            observed_title=event.title[:300],
            observed_at=_observed_at(event),
            reliability_score=_effective_reliability(event),
            similarity_score=Decimal("1.0000"),
            match_kind="origin",
        )
    )
    await session.flush()


async def _recompute_corroboration(
    session: AsyncSession, tenant_id: UUID, event: EventModel
) -> None:
    rows = await _list_corroborations(session, tenant_id, event.id)
    if not rows:
        event.independent_source_count = 1
        event.corroboration_score = _effective_reliability(event).quantize(
            Decimal("0.0001"), rounding=ROUND_HALF_UP
        )
        event.corroboration_status = "single_source"
        return
    count = len({row.source_key for row in rows})
    event.independent_source_count = count
    event.corroboration_score = corroboration_score([row.reliability_score for row in rows])
    event.corroboration_status = corroboration_status(count)


async def _apply_corroborating_observation(
    session: AsyncSession,
    tenant_id: UUID,
    canonical: EventModel,
    candidate: EventModel,
    *,
    similarity: Decimal,
    match_kind: str,
) -> bool:
    """Record a merged observation; returns True if a new independent source row was added."""
    canonical.duplicate_count += 1
    await _ensure_origin_corroboration(session, tenant_id, canonical)
    source_key, source_domain = derive_source_key(
        source_url=candidate.source_url,
        source_id=candidate.source_id,
        title=candidate.title,
        body=candidate.body,
    )
    existing = (
        await session.execute(
            select(EventCorroborationModel.id).where(
                EventCorroborationModel.tenant_id == tenant_id,
                EventCorroborationModel.event_id == canonical.id,
                EventCorroborationModel.source_key == source_key,
            )
        )
    ).scalar_one_or_none()
    added = False
    if existing is None:
        session.add(
            EventCorroborationModel(
                id=uuid4(),
                tenant_id=tenant_id,
                event_id=canonical.id,
                source_id=candidate.source_id,
                source_key=source_key,
                source_domain=source_domain,
                source_url=candidate.source_url,
                observed_title=candidate.title[:300],
                observed_at=_observed_at(candidate),
                reliability_score=_effective_reliability(candidate),
                similarity_score=similarity,
                match_kind=match_kind,
            )
        )
        await session.flush()
        added = True
    await _recompute_corroboration(session, tenant_id, canonical)
    return added


async def _find_exact_event(
    session: AsyncSession, tenant_id: UUID, fingerprint: str
) -> EventModel | None:
    return (
        await session.execute(
            select(EventModel).where(
                EventModel.tenant_id == tenant_id,
                EventModel.fingerprint == fingerprint,
            )
        )
    ).scalar_one_or_none()


async def _find_near_duplicate(
    session: AsyncSession, tenant_id: UUID, candidate: EventModel
) -> tuple[EventModel | None, float]:
    recent = (
        (
            await session.execute(
                select(EventModel)
                .where(EventModel.tenant_id == tenant_id)
                .order_by(EventModel.retrieved_at.desc(), EventModel.id.asc())
                .limit(_NEAR_DUPLICATE_CANDIDATE_LIMIT)
            )
        )
        .scalars()
        .all()
    )
    best_event: EventModel | None = None
    best_score = 0.0
    for other in recent:
        score, qualifies = near_duplicate_score(
            a_title=candidate.title,
            a_body=candidate.body,
            a_ports=candidate.port_codes or [],
            a_countries=candidate.countries or [],
            b_title=other.title,
            b_body=other.body,
            b_ports=other.port_codes or [],
            b_countries=other.countries or [],
        )
        if qualifies and score > best_score:
            best_event = other
            best_score = score
    return best_event, best_score


async def store_event_observation(
    session: AsyncSession,
    tenant_id: UUID,
    candidate: EventModel,
) -> tuple[EventModel, bool, bool, bool]:
    """Store or merge a candidate event observation with corroboration.

    Returns ``(canonical_event, created, deduplicated, added_corroboration)`` where
    ``created`` is True only when a new canonical event was inserted and
    ``added_corroboration`` is True when a new independent source row was persisted.
    """
    existing = await _find_exact_event(session, tenant_id, candidate.fingerprint)
    if existing is not None:
        added = await _apply_corroborating_observation(
            session,
            tenant_id,
            existing,
            candidate,
            similarity=Decimal("1.0000"),
            match_kind="exact",
        )
        return existing, False, True, added

    near_match, near_score = await _find_near_duplicate(session, tenant_id, candidate)
    if near_match is not None:
        added = await _apply_corroborating_observation(
            session,
            tenant_id,
            near_match,
            candidate,
            similarity=quantize_similarity(near_score),
            match_kind="near_duplicate",
        )
        return near_match, False, True, added

    try:
        async with session.begin_nested():
            session.add(candidate)
            await session.flush()
    except IntegrityError:
        raced = await _find_exact_event(session, tenant_id, candidate.fingerprint)
        if raced is None:
            raise
        added = await _apply_corroborating_observation(
            session,
            tenant_id,
            raced,
            candidate,
            similarity=Decimal("1.0000"),
            match_kind="exact",
        )
        return raced, False, True, added

    await _ensure_origin_corroboration(session, tenant_id, candidate)
    await _recompute_corroboration(session, tenant_id, candidate)
    return candidate, True, False, True


async def list_event_corroborations(
    session: AsyncSession, tenant_id: UUID, event_id: UUID
) -> list[EventCorroborationModel] | None:
    """Return corroborations for a tenant-owned event, or None when not owned/found."""
    owned = (
        await session.execute(
            select(EventModel.id).where(
                EventModel.id == event_id,
                EventModel.tenant_id == tenant_id,
            )
        )
    ).scalar_one_or_none()
    if owned is None:
        return None
    return await _list_corroborations(session, tenant_id, event_id)
