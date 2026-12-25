"""Deterministic proactive monitoring rule evaluation, dedup, and cooldown helpers."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

RULE_TYPES = (
    "exposure_threshold",
    "critical_supplier_region_event",
    "shipment_delay",
    "inventory_below_safety",
    "new_event_for_investigation",
)


@dataclass(frozen=True, slots=True)
class MonitorRuleSpec:
    """Rule configuration evaluated deterministically against monitoring context."""

    id: str
    name: str
    rule_type: str
    threshold: Decimal | None = None
    severity: str = "medium"
    cooldown_seconds: int = 3600
    params: dict[str, Any] = field(default_factory=dict)
    enabled: bool = True


@dataclass(frozen=True, slots=True)
class MonitoringContext:
    """Tenant-scoped facts available during scheduled/event-driven rule evaluation."""

    event_id: str | None = None
    event_title: str = ""
    event_category: str = ""
    event_severity: str = "medium"
    event_countries: tuple[str, ...] = ()
    event_ports: tuple[str, ...] = ()
    affected_supplier_count: int = 0
    critical_supplier_countries: tuple[str, ...] = ()
    affected_po_count: int = 0
    affected_po_value: Decimal | None = None
    delayed_shipment_count: int = 0
    lowest_inventory_days: Decimal | None = None
    investigated_event_ids: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class RuleTrigger:
    """Deterministic rule evaluation outcome."""

    triggered: bool
    dedup_key: str
    title: str
    message: str
    severity: str
    metadata: dict[str, Any] = field(default_factory=dict)


def default_monitoring_rules(_tenant_id: str) -> list[dict[str, Any]]:
    """Return tenant default monitoring rules (deterministic names/config)."""
    return [
        {
            "name": "High-value PO exposure",
            "rule_type": "exposure_threshold",
            "threshold": Decimal("50000"),
            "severity": "high",
            "cooldown_seconds": 1800,
            "params": {"metric": "po_value"},
            "enabled": True,
        },
        {
            "name": "Critical supplier region event",
            "rule_type": "critical_supplier_region_event",
            "threshold": None,
            "severity": "critical",
            "cooldown_seconds": 1800,
            "params": {},
            "enabled": True,
        },
        {
            "name": "Shipment delay detected",
            "rule_type": "shipment_delay",
            "threshold": Decimal("1"),
            "severity": "high",
            "cooldown_seconds": 3600,
            "params": {},
            "enabled": True,
        },
        {
            "name": "Inventory below safety stock",
            "rule_type": "inventory_below_safety",
            "threshold": Decimal("7"),
            "severity": "medium",
            "cooldown_seconds": 3600,
            "params": {},
            "enabled": True,
        },
        {
            "name": "New severe event requires investigation",
            "rule_type": "new_event_for_investigation",
            "threshold": None,
            "severity": "medium",
            "cooldown_seconds": 900,
            "params": {"severities": ["high", "critical"]},
            "enabled": True,
        },
    ]


def _not_triggered(rule: MonitorRuleSpec, dedup_key: str) -> RuleTrigger:
    return RuleTrigger(
        triggered=False,
        dedup_key=dedup_key,
        title=rule.name,
        message="Condition not met.",
        severity=rule.severity,
    )


def evaluate_rule(rule: MonitorRuleSpec, context: MonitoringContext) -> RuleTrigger:
    """Evaluate one rule deterministically. Never performs I/O or LLM calls."""
    if not rule.enabled:
        return _not_triggered(rule, f"{rule.rule_type}:disabled")
    if rule.rule_type not in RULE_TYPES:
        return _not_triggered(rule, f"unsupported:{rule.rule_type}")

    if rule.rule_type == "exposure_threshold":
        metric = str(rule.params.get("metric", "po_value"))
        threshold = rule.threshold
        if threshold is None:
            return _not_triggered(rule, f"exposure_threshold:{metric}:no_threshold")
        if metric == "supplier_count":
            value = Decimal(context.affected_supplier_count)
            dedup = f"exposure_threshold:supplier_count:{context.event_id or 'global'}"
        else:
            if context.affected_po_value is None:
                return _not_triggered(rule, "exposure_threshold:po_value:no_data")
            metric = "po_value"
            value = context.affected_po_value
            dedup = f"exposure_threshold:po_value:{context.event_id or 'global'}"
        if value >= threshold:
            return RuleTrigger(
                triggered=True,
                dedup_key=dedup,
                title=f"{rule.name}: {metric} {value} >= {threshold}",
                message=(
                    f"Exposure threshold breached ({metric}={value}, threshold={threshold}) "
                    f"for event '{context.event_title or 'portfolio'}'."
                ),
                severity=rule.severity,
                metadata={
                    "rule_type": rule.rule_type,
                    "metric": metric,
                    "value": str(value),
                    "threshold": str(threshold),
                },
            )
        return _not_triggered(rule, dedup)

    if rule.rule_type == "critical_supplier_region_event":
        event_countries = set(context.event_countries)
        critical_countries = set(context.critical_supplier_countries)
        overlap = sorted(event_countries & critical_countries)
        if overlap:
            return RuleTrigger(
                triggered=True,
                dedup_key=f"critical_region:{','.join(overlap)}:{context.event_id or 'global'}",
                title=f"{rule.name}: {', '.join(overlap)}",
                message=(
                    f"Event '{context.event_title or context.event_id or 'unknown'}' affects "
                    f"countries with critical suppliers: {', '.join(overlap)}."
                ),
                severity=rule.severity,
                metadata={"rule_type": rule.rule_type, "countries": overlap},
            )
        return _not_triggered(rule, "critical_region:none")

    if rule.rule_type == "shipment_delay":
        threshold = rule.threshold if rule.threshold is not None else Decimal("1")
        count = Decimal(context.delayed_shipment_count)
        dedup = f"shipment_delay:{context.event_id or 'global'}"
        if count >= threshold and count > 0:
            return RuleTrigger(
                triggered=True,
                dedup_key=dedup,
                title=f"{rule.name}: {context.delayed_shipment_count} delayed shipment(s)",
                message=(
                    f"{context.delayed_shipment_count} shipment(s) are delayed or on customs "
                    f"hold (threshold={threshold})."
                ),
                severity=rule.severity,
                metadata={
                    "rule_type": rule.rule_type,
                    "delayed_shipment_count": context.delayed_shipment_count,
                },
            )
        return _not_triggered(rule, dedup)

    if rule.rule_type == "inventory_below_safety":
        threshold = rule.threshold if rule.threshold is not None else Decimal("7")
        days = context.lowest_inventory_days
        dedup = f"inventory_below_safety:{context.event_id or 'global'}"
        if days is not None and days < threshold:
            return RuleTrigger(
                triggered=True,
                dedup_key=dedup,
                title=f"{rule.name}: coverage {days}d < {threshold}d",
                message=(
                    f"Lowest SKU inventory coverage is {days} day(s), below safety threshold "
                    f"{threshold} day(s)."
                ),
                severity=rule.severity,
                metadata={
                    "rule_type": rule.rule_type,
                    "lowest_inventory_days": str(days),
                    "threshold": str(threshold),
                },
            )
        return _not_triggered(rule, dedup)

    # new_event_for_investigation
    raw_severities = rule.params.get("severities", ["high", "critical"])
    allowed_severities = (
        {str(s).lower() for s in raw_severities}
        if isinstance(raw_severities, list)
        else {"high", "critical"}
    )
    raw_categories = rule.params.get("categories")
    allowed_categories = (
        {str(c).lower() for c in raw_categories} if isinstance(raw_categories, list) else None
    )
    event_id = context.event_id
    dedup = f"new_event:{event_id or 'none'}"
    severity_ok = context.event_severity.lower() in allowed_severities
    category_ok = allowed_categories is None or context.event_category.lower() in allowed_categories
    not_investigated = event_id is not None and event_id not in set(context.investigated_event_ids)
    if event_id is not None and severity_ok and category_ok and not_investigated:
        return RuleTrigger(
            triggered=True,
            dedup_key=dedup,
            title=f"{rule.name}: {context.event_title or event_id}",
            message=(
                f"Event '{context.event_title or event_id}' (severity={context.event_severity}, "
                f"category={context.event_category}) has no investigation yet."
            ),
            severity=rule.severity,
            metadata={
                "rule_type": rule.rule_type,
                "event_id": event_id,
                "event_severity": context.event_severity,
            },
        )
    return _not_triggered(rule, dedup)


def _as_utc(value: datetime) -> datetime:
    """Normalize a datetime to aware UTC (naive values from SQLite are assumed UTC)."""
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def should_suppress(
    *,
    last_triggered_at: datetime | None,
    now: datetime,
    cooldown_seconds: int,
) -> bool:
    """Return True when an alert for the same condition fired within cooldown."""
    if last_triggered_at is None or cooldown_seconds <= 0:
        return False
    elapsed = (_as_utc(now) - _as_utc(last_triggered_at)).total_seconds()
    return 0 <= elapsed < cooldown_seconds


def cooldown_bucket(now: datetime, cooldown_seconds: int) -> int:
    """Stable time bucket used to keep suppression keys unique across windows."""
    window = max(1, cooldown_seconds)
    return int(_as_utc(now).timestamp()) // window


def suppression_key(rule_id: str, dedup_key: str, now: datetime, cooldown_seconds: int) -> str:
    """Unique constraint key allowing one alert per rule/condition per cooldown window."""
    return f"{rule_id}:{dedup_key}:{cooldown_bucket(now, cooldown_seconds)}"
