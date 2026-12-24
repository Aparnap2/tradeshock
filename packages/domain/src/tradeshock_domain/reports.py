"""Tenant report catalogue and safe CSV rendering helpers."""

from __future__ import annotations

import csv
import io
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

_CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


@dataclass(frozen=True, slots=True)
class ReportDefinition:
    key: str
    title: str
    description: str
    columns: tuple[str, ...]


REPORT_CATALOG: tuple[ReportDefinition, ...] = (
    ReportDefinition(
        key="events",
        title="Event Intelligence Report",
        description=(
            "Normalized external events with category, severity, countries, ports, "
            "and review status."
        ),
        columns=(
            "id",
            "title",
            "category",
            "severity",
            "countries",
            "port_codes",
            "review_status",
            "is_synthetic",
            "retrieved_at",
        ),
    ),
    ReportDefinition(
        key="suppliers",
        title="Supplier Risk Report",
        description=(
            "Supplier master data with criticality, substitutability, lead time, and quality score."
        ),
        columns=(
            "id",
            "external_code",
            "name",
            "country_code",
            "criticality",
            "substitutability",
            "on_time_rate",
            "avg_lead_time_days",
            "data_quality_score",
            "is_synthetic",
        ),
    ),
    ReportDefinition(
        key="exposure",
        title="Business Exposure Report",
        description="Open purchase orders by supplier with value, expected delivery, and status.",
        columns=(
            "po_number",
            "supplier_name",
            "sku_code",
            "quantity",
            "total_value",
            "currency",
            "expected_delivery_date",
            "status",
        ),
    ),
    ReportDefinition(
        key="investigations",
        title="Investigation Summary Report",
        description="Bounded investigation outcomes, confidence, evidence counts, and stage.",
        columns=(
            "id",
            "event_id",
            "status",
            "stage",
            "confidence",
            "has_conflicts",
            "engine_mode",
            "tokens_used",
            "steps_executed",
            "created_at",
        ),
    ),
    ReportDefinition(
        key="scenarios",
        title="Scenario Comparison Report",
        description="Persisted deterministic scenarios with formula version and missing inputs.",
        columns=(
            "id",
            "name",
            "formula_version",
            "missing_inputs",
            "created_at",
        ),
    ),
    ReportDefinition(
        key="recommendations",
        title="Mitigation Recommendations Report",
        description="Ranked mitigation options with cost, lead time, score, and decision status.",
        columns=(
            "id",
            "option_key",
            "title",
            "action_type",
            "weighted_score",
            "estimated_cost_usd",
            "time_to_effect_days",
            "requires_approval",
            "decision_status",
        ),
    ),
    ReportDefinition(
        key="monitoring",
        title="Monitoring & Alerts Report",
        description="Triggered monitoring alerts with severity, status, rule, and timestamps.",
        columns=(
            "id",
            "rule_name",
            "title",
            "severity",
            "status",
            "dedup_key",
            "triggered_at",
            "acknowledged_at",
            "resolved_at",
        ),
    ),
    ReportDefinition(
        key="decisions",
        title="Decision & Action Governance Report",
        description="Action requests, approvals, execution, and independent verification outcomes.",
        columns=(
            "id",
            "action_type",
            "approval_status",
            "execution_status",
            "verification_status",
            "dry_run",
            "attempts",
            "created_at",
        ),
    ),
)


def get_report_definition(key: str) -> ReportDefinition | None:
    for definition in REPORT_CATALOG:
        if definition.key == key:
            return definition
    return None


def neutralize_csv_cell(value: Any) -> str:
    """Prevent spreadsheet formula injection by prefixing risky leading characters."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    text = str(value)
    if text and text[0] in _CSV_FORMULA_PREFIXES:
        return "'" + text
    return text


def render_csv(columns: Sequence[str], rows: Sequence[dict[str, Any]]) -> str:
    """Render rows as RFC-4180-style CSV with formula-injection neutralization."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow([neutralize_csv_cell(col) for col in columns])
    for row in rows:
        writer.writerow([neutralize_csv_cell(row.get(col)) for col in columns])
    return buffer.getvalue()
