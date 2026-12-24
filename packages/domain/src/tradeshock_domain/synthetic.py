"""Deterministic synthetic supply-chain dataset generator (explicitly labelled)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class SyntheticSupplier:
    external_code: str
    name: str
    country_code: str
    criticality: str
    substitutability: str
    on_time_rate: Decimal
    avg_lead_time_days: int
    site_name: str
    region: str
    port_code: str


@dataclass(frozen=True, slots=True)
class SyntheticSkuBundle:
    sku_code: str
    product_name: str
    category: str
    material_name: str
    supplier_code: str
    unit: str
    unit_cost: Decimal
    currency: str
    on_hand_qty: Decimal
    avg_daily_demand: Decimal
    safety_stock_days: int
    po_number: str
    po_qty: Decimal
    expected_delivery_days: int
    shipment_ref: str
    carrier: str
    origin_port: str
    dest_port: str


@dataclass(frozen=True, slots=True)
class SyntheticScenarioDataset:
    """Coherent synthetic dataset modelling a US distributor sourcing overseas."""

    scenario_name: str
    is_synthetic: bool
    assumptions: tuple[str, ...]
    suppliers: tuple[SyntheticSupplier, ...]
    bundles: tuple[SyntheticSkuBundle, ...]
    reference_date: date


def generate_disruption_demo_dataset(
    *,
    reference_date: date | None = None,
) -> SyntheticScenarioDataset:
    """Return a deterministic synthetic dataset for a critical supplier disruption.

    All emitted records are strictly synthetic test/demo fixtures and MUST NOT
    be represented as real-world supplier data or predictive benchmarks.
    """
    ref = reference_date or date(2026, 12, 1)
    suppliers = (
        SyntheticSupplier(
            external_code="SUP-TW-001",
            name="Pacific Precision Components Ltd.",
            country_code="TW",
            criticality="critical",
            substitutability="single_source",
            on_time_rate=Decimal("0.91"),
            avg_lead_time_days=28,
            site_name="Kaohsiung Fab 2",
            region="Southern Taiwan",
            port_code="TWKHH",
        ),
        SyntheticSupplier(
            external_code="SUP-VN-002",
            name="Mekong Industrial Assemblies Co.",
            country_code="VN",
            criticality="high",
            substitutability="medium",
            on_time_rate=Decimal("0.88"),
            avg_lead_time_days=32,
            site_name="Hai Phong Plant",
            region="Northern Vietnam",
            port_code="VNHPH",
        ),
        SyntheticSupplier(
            external_code="SUP-MX-003",
            name="Sierra Norte Electromechanical SA",
            country_code="MX",
            criticality="medium",
            substitutability="high",
            on_time_rate=Decimal("0.95"),
            avg_lead_time_days=12,
            site_name="Monterrey Hub",
            region="Nuevo Leon",
            port_code="MXMTY",
        ),
    )
    bundles = (
        SyntheticSkuBundle(
            sku_code="SKU-CTRL-400",
            product_name="Industrial Servo Controller 400W",
            category="Electronics",
            material_name="Power MOSFET Module",
            supplier_code="SUP-TW-001",
            unit="unit",
            unit_cost=Decimal("185.00"),
            currency="USD",
            on_hand_qty=Decimal("180"),
            avg_daily_demand=Decimal("12"),
            safety_stock_days=14,
            po_number="PO-2026-1001",
            po_qty=Decimal("500"),
            expected_delivery_days=18,
            shipment_ref="SHP-TW-9001",
            carrier="Pacific Maritime Line",
            origin_port="TWKHH",
            dest_port="USLAX",
        ),
        SyntheticSkuBundle(
            sku_code="SKU-SENS-220",
            product_name="Optical Torque Sensor 220",
            category="Sensors",
            material_name="Encapsulated Optical Die",
            supplier_code="SUP-TW-001",
            unit="unit",
            unit_cost=Decimal("92.50"),
            currency="USD",
            on_hand_qty=Decimal("420"),
            avg_daily_demand=Decimal("15"),
            safety_stock_days=14,
            po_number="PO-2026-1002",
            po_qty=Decimal("600"),
            expected_delivery_days=22,
            shipment_ref="SHP-TW-9002",
            carrier="Pacific Maritime Line",
            origin_port="TWKHH",
            dest_port="USLAX",
        ),
        SyntheticSkuBundle(
            sku_code="SKU-HARN-080",
            product_name="Shielded Wiring Harness 80cm",
            category="Assemblies",
            material_name="Copper Litz Cable",
            supplier_code="SUP-VN-002",
            unit="unit",
            unit_cost=Decimal("34.00"),
            currency="USD",
            on_hand_qty=Decimal("1200"),
            avg_daily_demand=Decimal("30"),
            safety_stock_days=10,
            po_number="PO-2026-1003",
            po_qty=Decimal("1000"),
            expected_delivery_days=25,
            shipment_ref="SHP-VN-9003",
            carrier="TransAsia Freight",
            origin_port="VNHPH",
            dest_port="USLGB",
        ),
    )
    assumptions = (
        "Synthetic dataset only - not real customer data or predictive benchmark.",
        "Single US West Coast distributor importing industrial automation components.",
        "All monetary values are in USD; unit demand is constant synthetic average.",
        f"Reference date anchored to {ref.isoformat()} with POs arriving within 18-25 days.",
        f"Safety stock horizon starts {(ref + timedelta(days=1)).isoformat()}.",
    )
    return SyntheticScenarioDataset(
        scenario_name="kaohsiung-critical-supplier-disruption",
        is_synthetic=True,
        assumptions=assumptions,
        suppliers=suppliers,
        bundles=bundles,
        reference_date=ref,
    )
