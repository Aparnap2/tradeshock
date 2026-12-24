"""External event connector parsers and deterministic synthetic feed generator.

Network fetching lives at the API edge; this module is pure and parser-bounded.
"""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from typing import Any

from tradeshock_domain.normalization import clean_external_text, normalize_severity

MAX_FEED_ITEMS = 100
_DTD_MARKERS = ("<!DOCTYPE", "<!ENTITY")


@dataclass(frozen=True, slots=True)
class RawEventRecord:
    """Normalized-external-record shape emitted by every connector adapter."""

    external_id: str | None
    title: str
    body: str
    source_url: str | None = None
    category: str | None = None
    severity: str = "medium"
    published_at: datetime | None = None
    is_synthetic: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)


def _parse_datetime(value: str | None) -> datetime | None:
    if value is None or not value.strip():
        return None
    raw = value.strip()
    try:
        dt = parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt.astimezone(UTC)
    except (TypeError, ValueError):
        pass
    try:
        iso = raw.replace("Z", "+00:00")
        dt = datetime.fromisoformat(iso)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt.astimezone(UTC)
    except ValueError:
        return None


def _local_name(tag: str) -> str:
    if "}" in tag:
        return tag.rsplit("}", 1)[1].lower()
    return tag.lower()


def _child_text(element: ET.Element, names: tuple[str, ...]) -> str | None:
    for child in element:
        if _local_name(child.tag) in names:
            text = "".join(child.itertext()).strip()
            if text:
                return text
    return None


def semaphore_limit(limit: int) -> int:
    """Clamp a requested item limit into a safe positive bound."""
    return max(1, min(MAX_FEED_ITEMS, limit))


def parse_rss_feed(xml_text: str, *, limit: int = 50) -> list[RawEventRecord]:
    """Parse RSS 2.0 / Atom items into bounded ``RawEventRecord`` values."""
    if not isinstance(xml_text, str) or not xml_text.strip():
        raise ValueError("RSS payload is empty.")
    head = xml_text[:4000].upper()
    if any(marker in head for marker in _DTD_MARKERS):
        raise ValueError("DTD and entity declarations are not permitted in RSS payloads.")
    try:
        root = ET.fromstring(xml_text)  # noqa: S314 - DTD/entities rejected above
    except ET.ParseError as exc:
        raise ValueError("Invalid RSS/Atom XML payload.") from exc

    records: list[RawEventRecord] = []
    for element in root.iter():
        if _local_name(element.tag) not in {"item", "entry"}:
            continue
        title_raw = _child_text(element, ("title",))
        if not title_raw:
            continue
        body_raw = (
            _child_text(element, ("description", "summary", "content", "encoded")) or title_raw
        )
        link = _child_text(element, ("link", "id", "guid"))
        published = _parse_datetime(
            _child_text(element, ("pubdate", "published", "updated", "date"))
        )
        external_id = _child_text(element, ("guid", "id")) or link
        category = _child_text(element, ("category",))
        title = clean_external_text(title_raw, max_length=300)
        body = clean_external_text(body_raw, max_length=20000)
        if not title:
            continue
        records.append(
            RawEventRecord(
                external_id=external_id,
                title=title,
                body=body,
                source_url=link if link and link.startswith(("http://", "https://")) else None,
                category=category,
                severity="medium",
                published_at=published,
                is_synthetic=False,
                metadata={"adapter": "rss"},
            )
        )
        if len(records) >= semaphore_limit(limit):
            break
    return records


def _list_us(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(v).strip()[:64] for v in value if str(v).strip()][:20]
    return []


def _parse_generic_item(item: dict[str, Any], *, adapter: str) -> RawEventRecord | None:
    title_raw = item.get("title") or item.get("headline") or item.get("name")
    if not isinstance(title_raw, str) or not title_raw.strip():
        return None
    body_raw = (
        item.get("body")
        or item.get("description")
        or item.get("summary")
        or item.get("content")
        or item.get("text")
        or title_raw
    )
    if not isinstance(body_raw, str):
        body_raw = json.dumps(body_raw, sort_keys=True)[:20000]
    url = item.get("url") or item.get("link") or item.get("source_url")
    external_id = item.get("id") or item.get("guid") or item.get("external_id") or url
    published = item.get("published_at") or item.get("published") or item.get("date")
    published_at = _parse_datetime(str(published)) if published is not None else None
    category = item.get("category") if isinstance(item.get("category"), str) else None
    severity = normalize_severity(
        item.get("severity") if isinstance(item.get("severity"), str) else None
    )
    metadata: dict[str, Any] = {"adapter": adapter}
    for key in ("language", "domain", "sourcecountry", "source_country", "provider"):
        if isinstance(item.get(key), str):
            metadata[key] = item[key][:64]
    return RawEventRecord(
        external_id=str(external_id)[:200] if external_id else None,
        title=clean_external_text(title_raw, max_length=300),
        body=clean_external_text(body_raw, max_length=20000),
        source_url=str(url)[:500] if isinstance(url, str) and url.startswith("http") else None,
        category=category,
        severity=severity,
        published_at=published_at,
        is_synthetic=bool(item.get("is_synthetic", False)),
        metadata=metadata,
    )


def parse_json_events(payload: Any, *, limit: int = 50) -> list[RawEventRecord]:
    """Parse a JSON list or ``{"events": [...]}`` payload into records."""
    items: Any = payload
    if isinstance(payload, dict):
        items = payload.get("events")
        if items is None and "articles" in payload:
            return parse_gdelt_articles(payload, limit=limit)
    if not isinstance(items, list):
        raise ValueError("JSON payload must be a list or an object with an 'events' list.")
    records: list[RawEventRecord] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        parsed = _parse_generic_item(item, adapter="http_json")
        if parsed is None:
            continue
        records.append(parsed)
        if len(records) >= semaphore_limit(limit):
            break
    return records


def parse_gdelt_articles(payload: Any, *, limit: int = 50) -> list[RawEventRecord]:
    """Parse GDELT DOC 2.0 ``articles`` responses (title/url/seendate only)."""
    if not isinstance(payload, dict):
        raise ValueError("GDELT payload must be a JSON object with an 'articles' list.")
    articles = payload.get("articles")
    if not isinstance(articles, list):
        raise ValueError("GDELT payload missing 'articles' list.")
    records: list[RawEventRecord] = []
    for item in articles:
        if not isinstance(item, dict):
            continue
        title_raw = item.get("title")
        if not isinstance(title_raw, str) or not title_raw.strip():
            continue
        url = item.get("url")
        published_at = None
        seendate = item.get("seendate")
        if isinstance(seendate, str) and seendate.strip():
            try:
                published_at = datetime.strptime(seendate.strip(), "%Y%m%dT%H%M%SZ").replace(
                    tzinfo=UTC
                )
            except ValueError:
                published_at = _parse_datetime(seendate)
        title = clean_external_text(title_raw, max_length=300)
        metadata: dict[str, Any] = {"adapter": "gdelt"}
        for key in ("domain", "language", "sourcecountry"):
            if isinstance(item.get(key), str):
                metadata[key] = item[key][:64]
        records.append(
            RawEventRecord(
                external_id=str(url)[:200] if isinstance(url, str) else None,
                title=title,
                body=title,
                source_url=(
                    str(url)[:500]
                    if isinstance(url, str) and url.startswith(("http://", "https://"))
                    else None
                ),
                category=None,
                severity="medium",
                published_at=published_at,
                is_synthetic=False,
                metadata=metadata,
            )
        )
        if len(records) >= semaphore_limit(limit):
            break
    return records


_SYNTHETIC_TEMPLATES: tuple[dict[str, str], ...] = (
    {
        "title": "Synthetic: Kaohsiung port shutdown disrupts TWKHH cargo",
        "body": (
            "Synthetic fixture only. A major berth closure at the port of Kaohsiung, "
            "Taiwan (TWKHH) halts cargo handling and blocks outbound shipments."
        ),
        "category": "logistics",
        "severity": "high",
    },
    {
        "title": "Synthetic: Typhoon suspends Hai Phong port operations",
        "body": (
            "Synthetic fixture only. Typhoon conditions close container terminals at "
            "Hai Phong, Vietnam (VNHPH), delaying freight and vessel departures."
        ),
        "category": "weather",
        "severity": "high",
    },
    {
        "title": "Synthetic: Customs strike slows Monterrey corridor shipments",
        "body": (
            "Synthetic fixture only. A customs strike and border inspection slowdown "
            "affects cargo moving through Monterrey, Mexico (MXMTY)."
        ),
        "category": "geopolitical",
        "severity": "medium",
    },
    {
        "title": "Synthetic: Container congestion builds at Shanghai terminal",
        "body": (
            "Synthetic fixture only. Port congestion in Shanghai, China (CNSHA) "
            "increases vessel waiting time and shipping delays."
        ),
        "category": "logistics",
        "severity": "medium",
    },
    {
        "title": "Synthetic: Export restriction announced on electronics components",
        "body": (
            "Synthetic fixture only. New export restrictions and licensing duties "
            "are announced for electronics components shipping from Taiwan."
        ),
        "category": "regulatory",
        "severity": "medium",
    },
)


def generate_synthetic_events(
    source_id: str,
    source_name: str,
    *,
    count: int = 3,
    sequence: int = 0,
) -> list[RawEventRecord]:
    """Generate deterministic synthetic feed records for offline connector demos."""
    bounded = max(1, min(20, count))
    total = len(_SYNTHETIC_TEMPLATES)
    offset = (max(0, sequence) * bounded) % total
    base = datetime(2026, 12, 1, tzinfo=UTC)
    records: list[RawEventRecord] = []
    for idx in range(bounded):
        template = _SYNTHETIC_TEMPLATES[(offset + idx) % total]
        stamp = base + timedelta(seconds=sequence * 3600 + idx * 60)
        records.append(
            RawEventRecord(
                external_id=f"syn-{source_id[:8]}-{sequence}-{idx}",
                title=template["title"],
                body=template["body"],
                source_url=None,
                category=template["category"],
                severity=template["severity"],
                published_at=stamp,
                is_synthetic=True,
                metadata={
                    "adapter": "synthetic",
                    "source_name": source_name,
                    "template_index": (_SYNTHETIC_TEMPLATES.index(template)),
                },
            )
        )
    return records
