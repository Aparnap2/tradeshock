"""Event taxonomy, normalization, deduplication, and deterministic entity extraction."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum

from tradeshock_domain.idempotency import compute_payload_hash


class EventCategory(StrEnum):
    """Frozen Phase 2 event taxonomy."""

    GEOPOLITICAL = "geopolitical"
    WEATHER = "weather"
    LOGISTICS = "logistics"
    REGULATORY = "regulatory"
    FINANCIAL = "financial"
    OPERATIONAL = "operational"


class EventSeverity(StrEnum):
    """External event severity (kept strictly separate from tenant business impact)."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


_CATEGORY_KEYWORDS: tuple[tuple[EventCategory, tuple[str, ...]], ...] = (
    (
        EventCategory.LOGISTICS,
        ("port", "shipping", "vessel", "freight", "customs", "cargo", "canal"),
    ),
    (EventCategory.WEATHER, ("typhoon", "hurricane", "flood", "earthquake", "storm", "wildfire")),
    (
        EventCategory.REGULATORY,
        ("tariff", "sanction", "embargo", "export ban", "duty", "restriction"),
    ),
    (
        EventCategory.GEOPOLITICAL,
        ("conflict", "blockade", "geopolitical", "border", "strike", "war"),
    ),
    (
        EventCategory.FINANCIAL,
        ("bankruptcy", "insolvency", "default", "credit downgrade", "liquidity"),
    ),
    (EventCategory.OPERATIONAL, ("outage", "fire", "shutdown", "recall", "shortage", "plant")),
)

_PORT_CODE_RE = re.compile(r"\b([A-Z]{5})\b")
_COUNTRY_TERMS: dict[str, str] = {
    "taiwan": "TW",
    "kaohsiung": "TW",
    "vietnam": "VN",
    "hai phong": "VN",
    "mexico": "MX",
    "monterrey": "MX",
    "china": "CN",
    "shanghai": "CN",
    "germany": "DE",
    "japan": "JP",
    "south korea": "KR",
    "united states": "US",
    "los angeles": "US",
}
_KNOWN_PORTS = frozenset({"TWKHH", "VNHPH", "USLAX", "USLGB", "MXMTY", "CNSHA", "NLRTM", "SGSIN"})


@dataclass(frozen=True, slots=True)
class ExtractedEntities:
    """Deterministic entity extraction output from normalized event text."""

    countries: tuple[str, ...]
    port_codes: tuple[str, ...]
    keywords: tuple[str, ...]
    suggested_category: EventCategory


def compute_event_fingerprint(title: str, body: str) -> str:
    """Compute a normalized deduplication fingerprint independent of whitespace/case."""
    norm_title = re.sub(r"\s+", " ", title.strip().lower())
    norm_body = re.sub(r"\s+", " ", body.strip().lower())
    return compute_payload_hash({"title": norm_title, "body": norm_body})


def classify_event_category(text: str) -> EventCategory:
    """Classify an event deterministically using weighted keyword counts."""
    lower = text.lower()
    best_cat = EventCategory.OPERATIONAL
    best_hits = 0
    for cat, terms in _CATEGORY_KEYWORDS:
        hits = sum(1 for term in terms if term in lower)
        if hits > best_hits:
            best_hits = hits
            best_cat = cat
    return best_cat


def extract_event_entities(title: str, body: str) -> ExtractedEntities:
    """Extract countries, UN/LOCODE port hints, and keywords deterministically."""
    combined = f"{title} {body}"
    lower = combined.lower()
    countries = sorted({code for term, code in _COUNTRY_TERMS.items() if term in lower})
    ports = sorted({m for m in _PORT_CODE_RE.findall(combined) if m in _KNOWN_PORTS})
    matched_kw = sorted(
        {term for _, terms in _CATEGORY_KEYWORDS for term in terms if term in lower}
    )
    return ExtractedEntities(
        countries=tuple(countries),
        port_codes=tuple(ports),
        keywords=tuple(matched_kw),
        suggested_category=classify_event_category(combined),
    )
