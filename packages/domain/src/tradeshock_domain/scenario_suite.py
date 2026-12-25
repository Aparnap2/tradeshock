"""Static deterministic qualification scenario suite (20-30 cases).

Each case records a stable identifier, a category (``business`` or
``adversarial``), a human description, and the expected outcome label used
by the qualification suite. The adversarial identifiers are frozen so the
suite cannot drift from the product brief.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ScenarioCase:
    scenario_id: str
    category: str
    description: str
    expected_outcome: str


ADVERSARIAL_EXPECTED_OUTCOMES = frozenset(
    {
        "duplicate_event",
        "conflicting_event",
        "false_report",
        "missing_data",
        "stale_data",
        "supplier_substitution",
        "model_unavailable",
        "llm_unavailable",
        "duplicate_approval",
        "receiver_timeout",
        "new_event_during_investigation",
        "cross_tenant_injection",
    }
)

_BUSINESS_CASES: tuple[ScenarioCase, ...] = (
    ScenarioCase(
        scenario_id="standard_supplier_delay",
        category="business",
        description="A supplier delay that leaves stock coverage intact.",
        expected_outcome="verified",
    ),
    ScenarioCase(
        scenario_id="severe_stockout",
        category="business",
        description="Demand exceeds on-hand stock by the delay horizon.",
        expected_outcome="needs_review",
    ),
    ScenarioCase(
        scenario_id="partial_shipment",
        category="business",
        description="A delayed shipment partially covers demand.",
        expected_outcome="needs_review",
    ),
    ScenarioCase(
        scenario_id="demand_spike",
        category="business",
        description="Average demand is higher than stock allows for the delay.",
        expected_outcome="needs_review",
    ),
    ScenarioCase(
        scenario_id="alt_sourcing_available",
        category="business",
        description="An alternative qualified supplier can cover the shortfall.",
        expected_outcome="verified",
    ),
    ScenarioCase(
        scenario_id="high_cost_emergency",
        category="business",
        description="Emergency procurement is available but materially expensive.",
        expected_outcome="needs_review",
    ),
    ScenarioCase(
        scenario_id="no_stockout",
        category="business",
        description="Inventory covers the full delay horizon.",
        expected_outcome="verified",
    ),
    ScenarioCase(
        scenario_id="boundary_coverage",
        category="business",
        description="Coverage lands exactly on the delay boundary.",
        expected_outcome="verified",
    ),
    ScenarioCase(
        scenario_id="multi_sku_aggregate",
        category="business",
        description="Several SKUs aggregate into one investigation outcome.",
        expected_outcome="needs_review",
    ),
    ScenarioCase(
        scenario_id="replacement_supplier",
        category="business",
        description="A replacement supplier becomes qualified during the delay.",
        expected_outcome="verified",
    ),
    ScenarioCase(
        scenario_id="reorder_point_trigger",
        category="business",
        description="Reorder point triggers before the delay horizon ends.",
        expected_outcome="needs_review",
    ),
    ScenarioCase(
        scenario_id="safety_stock_breach",
        category="business",
        description="Safety stock is breached within the delay horizon.",
        expected_outcome="needs_review",
    ),
)

_ADVERSARIAL_CASES: tuple[ScenarioCase, ...] = (
    ScenarioCase(
        scenario_id="duplicate_event",
        category="adversarial",
        description="A duplicate event arrives during investigation.",
        expected_outcome="duplicate_event",
    ),
    ScenarioCase(
        scenario_id="conflicting_event",
        category="adversarial",
        description="A conflicting event contradicts prior evidence.",
        expected_outcome="conflicting_event",
    ),
    ScenarioCase(
        scenario_id="false_report",
        category="adversarial",
        description="A report with insufficient corroboration is discarded.",
        expected_outcome="false_report",
    ),
    ScenarioCase(
        scenario_id="missing_data",
        category="adversarial",
        description="A required input is missing from the scenario snapshot.",
        expected_outcome="missing_data",
    ),
    ScenarioCase(
        scenario_id="stale_data",
        category="adversarial",
        description="Supplier or inventory data is stale relative to the event.",
        expected_outcome="stale_data",
    ),
    ScenarioCase(
        scenario_id="supplier_substitution",
        category="adversarial",
        description="A supplier substitution decision is required.",
        expected_outcome="supplier_substitution",
    ),
    ScenarioCase(
        scenario_id="model_unavailable",
        category="adversarial",
        description="The configured ML model version is unavailable.",
        expected_outcome="model_unavailable",
    ),
    ScenarioCase(
        scenario_id="llm_unavailable",
        category="adversarial",
        description="The LLM backend is unavailable during investigation.",
        expected_outcome="llm_unavailable",
    ),
    ScenarioCase(
        scenario_id="duplicate_approval",
        category="adversarial",
        description="A duplicate approval request is rejected.",
        expected_outcome="duplicate_approval",
    ),
    ScenarioCase(
        scenario_id="receiver_timeout",
        category="adversarial",
        description="The controlled receiver times out on dispatch.",
        expected_outcome="receiver_timeout",
    ),
    ScenarioCase(
        scenario_id="new_event_during_investigation",
        category="adversarial",
        description="A new event arrives during an active investigation.",
        expected_outcome="new_event_during_investigation",
    ),
    ScenarioCase(
        scenario_id="cross_tenant_injection",
        category="adversarial",
        description="A cross-tenant record is injected into tenant-scoped data.",
        expected_outcome="cross_tenant_injection",
    ),
)

SCENARIO_CASES: tuple[ScenarioCase, ...] = (*_BUSINESS_CASES, *_ADVERSARIAL_CASES)
