"""Shared ORM-to-contract serializers used across v0.2 API routes."""

from __future__ import annotations

from tradeshock_contracts.intelligence import ConnectorRunResponse
from tradeshock_contracts.lifecycle import (
    EventCorroborationResponse,
    EventResponse,
    EventSourceResponse,
)
from tradeshock_database.lifecycle_models import (
    ConnectorRunModel,
    EventCorroborationModel,
    EventModel,
    EventSourceModel,
)


def event_to_response(m: EventModel, *, deduplicated: bool = False) -> EventResponse:
    return EventResponse(
        id=m.id,
        title=m.title,
        category=m.category,
        severity=m.severity,
        fingerprint=m.fingerprint,
        countries=list(m.countries),
        port_codes=list(m.port_codes),
        keywords=list(m.keywords),
        prompt_injection_suspected=m.prompt_injection_suspected,
        duplicate_count=m.duplicate_count,
        review_status=m.review_status,
        published_at=m.published_at,
        retrieved_at=m.retrieved_at,
        is_synthetic=m.is_synthetic,
        deduplicated=deduplicated,
        normalized_title=m.normalized_title,
        language=m.language,
        source_reliability=m.source_reliability,
        source_id=m.source_id,
        source_url=m.source_url,
        corroboration_status=m.corroboration_status,
        independent_source_count=m.independent_source_count,
        corroboration_score=m.corroboration_score,
    )


def corroboration_to_response(m: EventCorroborationModel) -> EventCorroborationResponse:
    return EventCorroborationResponse(
        id=m.id,
        source_id=m.source_id,
        source_key=m.source_key,
        source_domain=m.source_domain,
        source_url=m.source_url,
        observed_title=m.observed_title,
        observed_at=m.observed_at,
        reliability_score=m.reliability_score,
        similarity_score=m.similarity_score,
        match_kind=m.match_kind,
    )


def source_to_response(m: EventSourceModel) -> EventSourceResponse:
    return EventSourceResponse(
        id=m.id,
        name=m.name,
        source_type=m.source_type,
        endpoint_url=m.endpoint_url,
        reliability_score=m.reliability_score,
        license_note=m.license_note,
        status=m.status,
        is_synthetic=m.is_synthetic,
        last_polled_at=m.last_polled_at,
        connector_config=dict(m.connector_config),
        last_error=m.last_error,
        consecutive_failures=m.consecutive_failures,
        poll_interval_seconds=m.poll_interval_seconds,
        next_poll_at=m.next_poll_at,
        poll_lease_owner=m.poll_lease_owner,
        poll_lease_expires_at=m.poll_lease_expires_at,
    )


def connector_run_to_response(m: ConnectorRunModel) -> ConnectorRunResponse:
    return ConnectorRunResponse(
        id=m.id,
        source_id=m.source_id,
        status=m.status,
        fetched_count=m.fetched_count,
        accepted_count=m.accepted_count,
        duplicate_count=m.duplicate_count,
        error_count=m.error_count,
        errors=list(m.errors_json),
        correlation_id=m.correlation_id,
        started_at=m.started_at,
        finished_at=m.finished_at,
        trigger_mode=m.trigger_mode,
        corroborated_count=m.corroborated_count,
    )
