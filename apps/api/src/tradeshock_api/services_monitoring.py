"""Proactive monitoring rule provisioning, context construction, and alert engine."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from tradeshock_api.services_exposure import compute_exposure
from tradeshock_contracts.intelligence import MonitoringEvaluateResponse
from tradeshock_database.lifecycle_models import (
    EventModel,
    InvestigationModel,
    MonitoringAlertModel,
    MonitoringNotificationModel,
    MonitoringRuleModel,
)
from tradeshock_database.supply_chain_models import (
    InventoryPositionModel,
    ShipmentModel,
    SupplierModel,
    SupplierSiteModel,
)
from tradeshock_domain.monitoring import (
    MonitoringContext,
    MonitorRuleSpec,
    default_monitoring_rules,
    evaluate_rule,
    should_suppress,
    suppression_key,
)


def rule_to_spec(rule: MonitoringRuleModel) -> MonitorRuleSpec:
    return MonitorRuleSpec(
        id=str(rule.id),
        name=rule.name,
        rule_type=rule.rule_type,
        threshold=rule.threshold,
        severity=rule.severity,
        cooldown_seconds=rule.cooldown_seconds,
        params=dict(rule.params),
        enabled=rule.enabled,
    )


async def ensure_default_rules(session: AsyncSession, tenant_id: UUID) -> list[MonitoringRuleModel]:
    """Provision default tenant monitoring rules once if no rules exist yet."""
    existing = (
        (
            await session.execute(
                select(MonitoringRuleModel)
                .where(MonitoringRuleModel.tenant_id == tenant_id)
                .order_by(MonitoringRuleModel.created_at.asc())
            )
        )
        .scalars()
        .all()
    )
    if existing:
        return list(existing)
    created: list[MonitoringRuleModel] = []
    for spec in default_monitoring_rules(str(tenant_id)):
        row = MonitoringRuleModel(
            id=uuid4(),
            tenant_id=tenant_id,
            name=str(spec["name"]),
            rule_type=str(spec["rule_type"]),
            threshold=spec["threshold"],
            severity=str(spec["severity"]),
            cooldown_seconds=int(spec["cooldown_seconds"]),
            params=dict(spec["params"]),
            enabled=bool(spec["enabled"]),
        )
        session.add(row)
        created.append(row)
    await session.flush()
    return created


async def build_monitoring_context(
    session: AsyncSession,
    tenant_id: UUID,
    *,
    event: EventModel | None = None,
    exposure_sup_ids: list[UUID] | None = None,
    affected_po_value: Decimal | None = None,
) -> MonitoringContext:
    suppliers = (
        (await session.execute(select(SupplierModel).where(SupplierModel.tenant_id == tenant_id)))
        .scalars()
        .all()
    )
    sites = (
        (
            await session.execute(
                select(SupplierSiteModel).where(SupplierSiteModel.tenant_id == tenant_id)
            )
        )
        .scalars()
        .all()
    )
    supplier_map = {s.id: s for s in suppliers}
    critical_countries: set[str] = set()
    for sup in suppliers:
        if sup.criticality == "critical" and sup.country_code:
            critical_countries.add(sup.country_code)
    for site in sites:
        site_supplier = supplier_map.get(site.supplier_id)
        if (
            site_supplier is not None
            and site_supplier.criticality == "critical"
            and site.country_code
        ):
            critical_countries.add(site.country_code)

    delayed_shipments = (
        (
            await session.execute(
                select(ShipmentModel.id).where(
                    ShipmentModel.tenant_id == tenant_id,
                    ShipmentModel.status.in_(["delayed", "customs_hold"]),
                )
            )
        )
        .scalars()
        .all()
    )
    inventory = (
        (
            await session.execute(
                select(InventoryPositionModel).where(InventoryPositionModel.tenant_id == tenant_id)
            )
        )
        .scalars()
        .all()
    )
    coverage_days: list[Decimal] = []
    for inv in inventory:
        if inv.on_hand_qty is None or inv.avg_daily_demand is None:
            continue
        if inv.avg_daily_demand <= 0:
            continue
        available = inv.on_hand_qty - (inv.reserved_qty or Decimal("0"))
        coverage_days.append((available / inv.avg_daily_demand).quantize(Decimal("0.01")))
    lowest_coverage = min(coverage_days) if coverage_days else None

    investigated = (
        (
            await session.execute(
                select(InvestigationModel.event_id).where(InvestigationModel.tenant_id == tenant_id)
            )
        )
        .scalars()
        .all()
    )
    investigated_ids = tuple(sorted({str(eid) for eid in investigated if eid is not None}))

    if event is not None:
        if exposure_sup_ids is None:
            exposure, sup_ids = await compute_exposure(session, tenant_id, event)
            if affected_po_value is None:
                affected_po_value = exposure.affected_po_value
        else:
            sup_ids = exposure_sup_ids
        return MonitoringContext(
            event_id=str(event.id),
            event_title=event.title,
            event_category=event.category,
            event_severity=event.severity,
            event_countries=tuple(event.countries),
            event_ports=tuple(event.port_codes),
            affected_supplier_count=len(sup_ids),
            critical_supplier_countries=tuple(sorted(critical_countries)),
            delayed_shipment_count=len(delayed_shipments),
            lowest_inventory_days=lowest_coverage,
            investigated_event_ids=investigated_ids,
        )
    return MonitoringContext(
        affected_supplier_count=len(suppliers),
        critical_supplier_countries=tuple(sorted(critical_countries)),
        delayed_shipment_count=len(delayed_shipments),
        lowest_inventory_days=lowest_coverage,
        investigated_event_ids=investigated_ids,
    )


async def evaluate_monitoring(
    session: AsyncSession,
    tenant_id: UUID,
    *,
    correlation_id: str,
    event: EventModel | None = None,
    exposure_sup_ids: list[UUID] | None = None,
    affected_po_value: Decimal | None = None,
    actor_user_id: UUID | None = None,
) -> MonitoringEvaluateResponse:
    """Evaluate all enabled tenant rules, persist alerts/notifications with dedup/cooldown."""
    rules = await ensure_default_rules(session, tenant_id)
    context = await build_monitoring_context(
        session,
        tenant_id,
        event=event,
        exposure_sup_ids=exposure_sup_ids,
        affected_po_value=affected_po_value,
    )
    now = datetime.now(UTC)
    triggered_alerts = 0
    suppressed = 0
    alert_ids: list[UUID] = []
    for rule in rules:
        if not rule.enabled:
            continue
        rule.last_evaluated_at = now
        trigger = evaluate_rule(rule_to_spec(rule), context)
        if not trigger.triggered:
            continue
        cooldown = max(1, rule.cooldown_seconds)
        recent = (
            await session.execute(
                select(MonitoringAlertModel.id)
                .where(
                    MonitoringAlertModel.tenant_id == tenant_id,
                    MonitoringAlertModel.rule_id == rule.id,
                    MonitoringAlertModel.dedup_key == trigger.dedup_key,
                    MonitoringAlertModel.triggered_at >= now - timedelta(seconds=cooldown),
                )
                .limit(1)
            )
        ).scalar_one_or_none()
        if recent is not None or should_suppress(
            last_triggered_at=rule.last_triggered_at,
            now=now,
            cooldown_seconds=cooldown,
        ):
            suppressed += 1
            continue
        sup_key = suppression_key(str(rule.id), trigger.dedup_key, now, cooldown)
        alert_id = uuid4()
        alert = MonitoringAlertModel(
            id=alert_id,
            tenant_id=tenant_id,
            rule_id=rule.id,
            event_id=event.id if event is not None else None,
            dedup_key=trigger.dedup_key,
            suppression_key=sup_key,
            title=trigger.title[:300],
            message=trigger.message,
            severity=trigger.severity,
            status="open",
            triggered_at=now,
            alert_metadata={**trigger.metadata, "rule_name": rule.name},
        )
        try:
            async with session.begin_nested():
                session.add(alert)
                await session.flush()
        except IntegrityError:
            suppressed += 1
            continue
        rule.last_triggered_at = now
        triggered_alerts += 1
        alert_ids.append(alert_id)
        payload = {
            "alert_id": str(alert_id),
            "title": trigger.title[:300],
            "severity": trigger.severity,
            "event_id": str(event.id) if event is not None else None,
            "correlation_id": correlation_id,
        }
        session.add(
            MonitoringNotificationModel(
                id=uuid4(),
                tenant_id=tenant_id,
                alert_id=alert_id,
                channel="in_app",
                recipient=str(actor_user_id) if actor_user_id else "tenant",
                status="delivered",
                payload=payload,
                sent_at=now,
            )
        )
        email_recipient = rule.params.get("email_recipient")
        if isinstance(email_recipient, str) and email_recipient.strip():
            session.add(
                MonitoringNotificationModel(
                    id=uuid4(),
                    tenant_id=tenant_id,
                    alert_id=alert_id,
                    channel="email",
                    recipient=email_recipient.strip()[:200],
                    status="skipped",
                    payload=payload,
                    error="Email delivery provider is not configured; recorded as skipped.",
                )
            )
    await session.flush()
    return MonitoringEvaluateResponse(
        evaluated_rules=sum(1 for r in rules if r.enabled),
        triggered_alerts=triggered_alerts,
        suppressed_duplicates=suppressed,
        alert_ids=alert_ids,
        evaluated_at=now,
    )
