"""v0.2 proactive monitoring routes: rules, alerts, notifications, evaluation."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from tradeshock_api.deps import get_auth_context, get_db_session, require_min_role
from tradeshock_api.services_monitoring import ensure_default_rules, evaluate_monitoring
from tradeshock_contracts.intelligence import (
    AlertResponse,
    MonitoringEvaluateRequest,
    MonitoringEvaluateResponse,
    MonitoringRuleCreateRequest,
    MonitoringRuleResponse,
    MonitoringRuleUpdateRequest,
    NotificationResponse,
)
from tradeshock_database.lifecycle_models import (
    EventModel,
    MonitoringAlertModel,
    MonitoringNotificationModel,
    MonitoringRuleModel,
)
from tradeshock_database.repositories import AuditRepository
from tradeshock_domain.auth import AuthContext, Role
from tradeshock_domain.errors import ConflictError, NotFoundError

router = APIRouter(prefix="/api/v1", tags=["monitoring"])


def _rule_response(rule: MonitoringRuleModel) -> MonitoringRuleResponse:
    return MonitoringRuleResponse(
        id=rule.id,
        name=rule.name,
        rule_type=rule.rule_type,
        threshold=rule.threshold,
        severity=rule.severity,
        cooldown_seconds=rule.cooldown_seconds,
        params=dict(rule.params),
        enabled=rule.enabled,
        last_evaluated_at=rule.last_evaluated_at,
        last_triggered_at=rule.last_triggered_at,
        created_at=rule.created_at,
        updated_at=rule.updated_at,
    )


def _alert_response(alert: MonitoringAlertModel, rule_name: str) -> AlertResponse:
    return AlertResponse(
        id=alert.id,
        rule_id=alert.rule_id,
        rule_name=rule_name,
        event_id=alert.event_id,
        investigation_id=alert.investigation_id,
        title=alert.title,
        message=alert.message,
        severity=alert.severity,
        status=alert.status,
        dedup_key=alert.dedup_key,
        triggered_at=alert.triggered_at,
        acknowledged_at=alert.acknowledged_at,
        resolved_at=alert.resolved_at,
        metadata=dict(alert.alert_metadata),
    )


def _notification_response(row: MonitoringNotificationModel) -> NotificationResponse:
    return NotificationResponse(
        id=row.id,
        alert_id=row.alert_id,
        channel=row.channel,
        recipient=row.recipient,
        status=row.status,
        payload=dict(row.payload),
        error=row.error,
        created_at=row.created_at,
        sent_at=row.sent_at,
    )


@router.get("/monitoring/rules", response_model=list[MonitoringRuleResponse])
async def list_monitoring_rules(
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[MonitoringRuleResponse]:
    rules = await ensure_default_rules(session, ctx.tenant_id)
    await session.commit()
    return [_rule_response(r) for r in rules]


@router.post(
    "/monitoring/rules",
    response_model=MonitoringRuleResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_monitoring_rule(
    body: MonitoringRuleCreateRequest,
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ANALYST))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> MonitoringRuleResponse:
    existing = (
        await session.execute(
            select(MonitoringRuleModel.id).where(
                MonitoringRuleModel.tenant_id == ctx.tenant_id,
                MonitoringRuleModel.name == body.name.strip(),
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError("A monitoring rule with this name already exists.")
    now = datetime.now(UTC)
    row = MonitoringRuleModel(
        id=uuid4(),
        tenant_id=ctx.tenant_id,
        name=body.name.strip(),
        rule_type=body.rule_type,
        threshold=body.threshold,
        severity=body.severity,
        cooldown_seconds=body.cooldown_seconds,
        params=dict(body.params),
        enabled=body.enabled,
        created_at=now,
        updated_at=now,
    )
    session.add(row)
    await AuditRepository(session).record(
        event_type="monitoring.rule_created",
        outcome="success",
        correlation_id=ctx.correlation_id,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user_id,
        metadata={"rule_id": str(row.id), "rule_type": row.rule_type},
    )
    await session.commit()
    return _rule_response(row)


@router.patch("/monitoring/rules/{rule_id}", response_model=MonitoringRuleResponse)
async def update_monitoring_rule(
    rule_id: UUID,
    body: MonitoringRuleUpdateRequest,
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ANALYST))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> MonitoringRuleResponse:
    rule = (
        await session.execute(
            select(MonitoringRuleModel).where(
                MonitoringRuleModel.id == rule_id,
                MonitoringRuleModel.tenant_id == ctx.tenant_id,
            )
        )
    ).scalar_one_or_none()
    if rule is None:
        raise NotFoundError("Monitoring rule not found.")
    updates = body.model_dump(exclude_unset=True)
    if "name" in updates and updates["name"] is not None:
        duplicate = (
            await session.execute(
                select(MonitoringRuleModel.id).where(
                    MonitoringRuleModel.tenant_id == ctx.tenant_id,
                    MonitoringRuleModel.name == str(updates["name"]).strip(),
                    MonitoringRuleModel.id != rule.id,
                )
            )
        ).scalar_one_or_none()
        if duplicate is not None:
            raise ConflictError("A monitoring rule with this name already exists.")
        rule.name = str(updates["name"]).strip()
    for field_name in ("severity", "threshold", "cooldown_seconds", "enabled"):
        if field_name in updates:
            setattr(rule, field_name, updates[field_name])
    if "params" in updates and updates["params"] is not None:
        rule.params = dict(updates["params"])
    rule.updated_at = datetime.now(UTC)
    await AuditRepository(session).record(
        event_type="monitoring.rule_updated",
        outcome="success",
        correlation_id=ctx.correlation_id,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user_id,
        metadata={"rule_id": str(rule.id), "fields": sorted(updates.keys())},
    )
    await session.commit()
    return _rule_response(rule)


@router.post("/monitoring/evaluate", response_model=MonitoringEvaluateResponse)
async def evaluate_monitoring_rules(
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ANALYST))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    body: MonitoringEvaluateRequest | None = None,
) -> MonitoringEvaluateResponse:
    event: EventModel | None = None
    if body is not None and body.event_id is not None:
        event = (
            await session.execute(
                select(EventModel).where(
                    EventModel.id == body.event_id,
                    EventModel.tenant_id == ctx.tenant_id,
                )
            )
        ).scalar_one_or_none()
        if event is None:
            raise NotFoundError("Event not found.")
    result = await evaluate_monitoring(
        session,
        ctx.tenant_id,
        correlation_id=ctx.correlation_id,
        event=event,
        actor_user_id=ctx.user_id,
    )
    await AuditRepository(session).record(
        event_type="monitoring.evaluated",
        outcome="success",
        correlation_id=ctx.correlation_id,
        tenant_id=ctx.tenant_id,
        actor_user_id=ctx.user_id,
        metadata={
            "event_id": str(event.id) if event is not None else None,
            "evaluated_rules": result.evaluated_rules,
            "triggered_alerts": result.triggered_alerts,
            "suppressed_duplicates": result.suppressed_duplicates,
        },
    )
    await session.commit()
    return result


@router.get("/monitoring/alerts", response_model=list[AlertResponse])
async def list_alerts(
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    severity: Annotated[str | None, Query()] = None,
) -> list[AlertResponse]:
    stmt = select(MonitoringAlertModel).where(MonitoringAlertModel.tenant_id == ctx.tenant_id)
    if status_filter:
        stmt = stmt.where(MonitoringAlertModel.status == status_filter)
    if severity:
        stmt = stmt.where(MonitoringAlertModel.severity == severity)
    rows = (
        (
            await session.execute(
                stmt.order_by(MonitoringAlertModel.triggered_at.desc()).limit(limit)
            )
        )
        .scalars()
        .all()
    )
    rule_names = {
        r.id: r.name
        for r in (
            (
                await session.execute(
                    select(MonitoringRuleModel).where(
                        MonitoringRuleModel.tenant_id == ctx.tenant_id
                    )
                )
            )
            .scalars()
            .all()
        )
    }
    return [_alert_response(a, rule_names.get(a.rule_id, "unknown")) for a in rows]


async def _get_alert_for_update(
    session: AsyncSession, tenant_id: UUID, alert_id: UUID
) -> MonitoringAlertModel:
    alert = (
        await session.execute(
            select(MonitoringAlertModel)
            .where(
                MonitoringAlertModel.id == alert_id,
                MonitoringAlertModel.tenant_id == tenant_id,
            )
            .with_for_update()
        )
    ).scalar_one_or_none()
    if alert is None:
        raise NotFoundError("Alert not found.")
    return alert


@router.post("/monitoring/alerts/{alert_id}/acknowledge", response_model=AlertResponse)
async def acknowledge_alert(
    alert_id: UUID,
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ANALYST))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AlertResponse:
    alert = await _get_alert_for_update(session, ctx.tenant_id, alert_id)
    if alert.status in {"resolved", "dismissed"}:
        raise ConflictError("Cannot acknowledge a resolved or dismissed alert.")
    if alert.status == "open":
        alert.status = "acknowledged"
        alert.acknowledged_at = datetime.now(UTC)
        alert.acknowledged_by_user_id = ctx.user_id
        await AuditRepository(session).record(
            event_type="monitoring.alert_acknowledged",
            outcome="success",
            correlation_id=ctx.correlation_id,
            tenant_id=ctx.tenant_id,
            actor_user_id=ctx.user_id,
            metadata={"alert_id": str(alert.id)},
        )
        await session.commit()
    rule_name = (
        await session.execute(
            select(MonitoringRuleModel.name).where(
                MonitoringRuleModel.id == alert.rule_id,
                MonitoringRuleModel.tenant_id == ctx.tenant_id,
            )
        )
    ).scalar_one_or_none()
    return _alert_response(alert, rule_name or "unknown")


@router.post("/monitoring/alerts/{alert_id}/resolve", response_model=AlertResponse)
async def resolve_alert(
    alert_id: UUID,
    ctx: Annotated[AuthContext, Depends(require_min_role(Role.ANALYST))],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AlertResponse:
    alert = await _get_alert_for_update(session, ctx.tenant_id, alert_id)
    if alert.status != "resolved":
        alert.status = "resolved"
        alert.resolved_at = datetime.now(UTC)
        await AuditRepository(session).record(
            event_type="monitoring.alert_resolved",
            outcome="success",
            correlation_id=ctx.correlation_id,
            tenant_id=ctx.tenant_id,
            actor_user_id=ctx.user_id,
            metadata={"alert_id": str(alert.id)},
        )
        await session.commit()
    rule_name = (
        await session.execute(
            select(MonitoringRuleModel.name).where(
                MonitoringRuleModel.id == alert.rule_id,
                MonitoringRuleModel.tenant_id == ctx.tenant_id,
            )
        )
    ).scalar_one_or_none()
    return _alert_response(alert, rule_name or "unknown")


@router.get("/monitoring/notifications", response_model=list[NotificationResponse])
async def list_notifications(
    ctx: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    alert_id: Annotated[UUID | None, Query()] = None,
) -> list[NotificationResponse]:
    stmt = select(MonitoringNotificationModel).where(
        MonitoringNotificationModel.tenant_id == ctx.tenant_id
    )
    if alert_id is not None:
        stmt = stmt.where(MonitoringNotificationModel.alert_id == alert_id)
    rows = (
        (
            await session.execute(
                stmt.order_by(MonitoringNotificationModel.created_at.desc()).limit(limit)
            )
        )
        .scalars()
        .all()
    )
    return [_notification_response(r) for r in rows]
