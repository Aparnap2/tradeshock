"""Pure Phase 3 explainable exposure-mapping engine."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Literal


@dataclass(frozen=True, slots=True)
class SupplierSnapshot:
    id: str
    name: str
    country_code: str | None
    criticality: str
    substitutability: str
    sites: tuple[tuple[str | None, str | None, str | None], ...]  # (country, region, port)


@dataclass(frozen=True, slots=True)
class EventSnapshot:
    id: str
    title: str
    category: str
    severity: str
    countries: tuple[str, ...]
    port_codes: tuple[str, ...]
    mentioned_supplier_names: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class AffectedSupplierMatch:
    supplier_id: str
    supplier_name: str
    exposure_type: Literal["direct", "indirect"]
    confidence: Decimal
    reasons: tuple[str, ...]
    criticality: str
    substitutability: str


@dataclass(frozen=True, slots=True)
class ExposureGap:
    entity_type: str
    entity_id: str
    missing_reason: str


@dataclass(frozen=True, slots=True)
class ExposureMapResult:
    event_id: str
    affected_suppliers: tuple[AffectedSupplierMatch, ...]
    gaps: tuple[ExposureGap, ...]
    overall_confidence: Decimal


def map_event_exposure(
    event: EventSnapshot,
    suppliers: list[SupplierSnapshot],
) -> ExposureMapResult:
    """Deterministically map an event to potentially affected suppliers and gaps."""
    event_countries = {c.upper() for c in event.countries}
    event_ports = {p.upper() for p in event.port_codes}
    mentioned = {n.lower() for n in event.mentioned_supplier_names}
    title_lower = event.title.lower()

    matches: list[AffectedSupplierMatch] = []
    gaps: list[ExposureGap] = []

    for sup in suppliers:
        reasons: list[str] = []
        confidence = Decimal("0.00")
        exposure_type: Literal["direct", "indirect"] = "indirect"

        if sup.country_code is None and not sup.sites:
            gaps.append(
                ExposureGap(
                    entity_type="supplier",
                    entity_id=sup.id,
                    missing_reason="missing_country_and_site_locations",
                )
            )

        if sup.name.lower() in mentioned or sup.name.lower() in title_lower:
            reasons.append(f"supplier_name_match:{sup.name}")
            confidence = max(confidence, Decimal("0.95"))
            exposure_type = "direct"

        for site_country, _region, site_port in sup.sites:
            if site_port and site_port.upper() in event_ports:
                reasons.append(f"site_port_match:{site_port.upper()}")
                confidence = max(confidence, Decimal("0.92"))
                exposure_type = "direct"
            if site_country and site_country.upper() in event_countries:
                reasons.append(f"site_country_match:{site_country.upper()}")
                confidence = max(confidence, Decimal("0.75"))

        if sup.country_code and sup.country_code.upper() in event_countries:
            reasons.append(f"supplier_country_match:{sup.country_code.upper()}")
            confidence = max(confidence, Decimal("0.70"))

        if reasons:
            matches.append(
                AffectedSupplierMatch(
                    supplier_id=sup.id,
                    supplier_name=sup.name,
                    exposure_type=exposure_type,
                    confidence=confidence.quantize(Decimal("0.01")),
                    reasons=tuple(sorted(set(reasons))),
                    criticality=sup.criticality,
                    substitutability=sup.substitutability,
                )
            )

    matches.sort(key=lambda m: (m.exposure_type == "direct", m.confidence), reverse=True)
    overall = (
        (sum((m.confidence for m in matches), Decimal("0")) / Decimal(len(matches))).quantize(
            Decimal("0.01")
        )
        if matches
        else Decimal("0.00")
    )
    return ExposureMapResult(
        event_id=event.id,
        affected_suppliers=tuple(matches),
        gaps=tuple(gaps),
        overall_confidence=overall,
    )
