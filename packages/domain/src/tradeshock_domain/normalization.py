"""v0.2 event normalization, source reliability, and related-event grouping."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from tradeshock_domain.events import EventCategory, extract_event_entities

_HTML_TAG_RE = re.compile(r"<[^>]{0,500}>")
_ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200d\ufeff]")
_WHITESPACE_RE = re.compile(r"\s+")
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

_VALID_CATEGORIES = frozenset(category.value for category in EventCategory)
_VALID_SEVERITIES = frozenset({"low", "medium", "high", "critical"})


@dataclass(frozen=True, slots=True)
class NormalizedEvent:
    """Deterministic normalization output for an ingested or connector event."""

    normalized_title: str
    normalized_body: str
    language: str
    category: str
    severity: str
    countries: tuple[str, ...]
    port_codes: tuple[str, ...]
    keywords: tuple[str, ...]
    extraction_metadata: dict[str, Any]


@dataclass(frozen=True, slots=True)
class RelatedEventCandidate:
    """Minimal projection of an event for deterministic related-event grouping."""

    event_id: str
    title: str
    category: str
    countries: tuple[str, ...]
    port_codes: tuple[str, ...]
    keywords: tuple[str, ...]
    severity: str = "medium"
    retrieved_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class RelatedEventMatch:
    """Related event with transparent similarity reasons."""

    event_id: str
    title: str
    category: str
    severity: str
    similarity: Decimal
    reasons: tuple[str, ...]
    retrieved_at: datetime | None


def clean_external_text(text: str, *, max_length: int = 20000) -> str:
    """Strip HTML tags, control/zero-width characters, and collapse whitespace."""
    stripped = _CONTROL_RE.sub("", text)
    stripped = _ZERO_WIDTH_RE.sub("", stripped)
    stripped = _HTML_TAG_RE.sub(" ", stripped)
    collapsed = _WHITESPACE_RE.sub(" ", stripped).strip()
    return collapsed[:max_length]


def normalize_title(title: str) -> str:
    """Return a bounded, whitespace-normalized headline."""
    return clean_external_text(title, max_length=300).strip()


def normalize_severity(severity: str | None, *, default: str = "medium") -> str:
    """Normalize an external severity token, defaulting when unrecognized."""
    if severity is None:
        return default
    cleaned = severity.strip().lower()
    return cleaned if cleaned in _VALID_SEVERITIES else default


def normalize_category(category: str | None, *, suggested: EventCategory) -> str:
    """Use an explicit valid category, otherwise the deterministic classifier output."""
    if category is not None:
        cleaned = category.strip().lower()
        if cleaned in _VALID_CATEGORIES:
            return cleaned
    return suggested.value


def detect_language(text: str) -> str:
    """Heuristic script-based language tag (never claims fluent detection)."""
    cjk = 0
    kana = 0
    hangul = 0
    cyrillic = 0
    arabic = 0
    latin = 0
    for ch in text[:2000]:
        code = ord(ch)
        if 0x3040 <= code <= 0x30FF:
            kana += 1
        elif 0x4E00 <= code <= 0x9FFF:
            cjk += 1
        elif 0xAC00 <= code <= 0xD7AF:
            hangul += 1
        elif 0x0400 <= code <= 0x04FF:
            cyrillic += 1
        elif 0x0600 <= code <= 0x06FF:
            arabic += 1
        elif ch.isalpha() and code < 0x0250:
            latin += 1
    if kana >= 2:
        return "ja"
    if hangul >= 2:
        return "ko"
    if cjk >= 2:
        return "zh"
    if cyrillic >= 2:
        return "ru"
    if arabic >= 2:
        return "ar"
    if latin > 0:
        return "en"
    return "und"


def coerce_reliability(value: Any) -> Decimal | None:
    """Clamp a source reliability value into [0, 1], preserving None."""
    if value is None:
        return None
    try:
        parsed = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    if parsed.is_nan():
        return None
    clamped = max(Decimal("0"), min(Decimal("1"), parsed))
    return clamped.quantize(Decimal("0.01"))


def build_extraction_metadata(
    *,
    title: str,
    body: str,
    source_reliability: Decimal | None = None,
    published_at: datetime | None = None,
    adapter: str | None = None,
) -> dict[str, Any]:
    """Build JSON-serializable lineage metadata for a normalized event."""
    combined = f"{title} {body}"
    words = [w for w in _WHITESPACE_RE.split(body.strip()) if w]
    meta: dict[str, Any] = {
        "char_length": len(body),
        "word_count": len(words),
        "title_char_length": len(title),
        "contains_url": "http://" in combined or "https://" in combined,
        "language": detect_language(combined),
        "source_reliability": (str(source_reliability) if source_reliability is not None else None),
        "published_at": published_at.isoformat() if published_at is not None else None,
    }
    if adapter:
        meta["adapter"] = adapter
    return meta


def normalize_event(
    title: str,
    body: str,
    *,
    category: str | None = None,
    severity: str | None = None,
    source_reliability: Decimal | None = None,
    published_at: datetime | None = None,
    adapter: str | None = None,
) -> NormalizedEvent:
    """Normalize an event's text, entities, category, severity, and metadata."""
    normalized_title = normalize_title(title)
    normalized_body = clean_external_text(body)
    extracted = extract_event_entities(normalized_title, normalized_body)
    reliable = coerce_reliability(source_reliability)
    chosen_category = normalize_category(category, suggested=extracted.suggested_category)
    chosen_severity = normalize_severity(severity)
    language = detect_language(f"{normalized_title} {normalized_body}")
    metadata = build_extraction_metadata(
        title=normalized_title,
        body=normalized_body,
        source_reliability=reliable,
        published_at=published_at,
        adapter=adapter,
    )
    return NormalizedEvent(
        normalized_title=normalized_title,
        normalized_body=normalized_body,
        language=language,
        category=chosen_category,
        severity=chosen_severity,
        countries=tuple(extracted.countries),
        port_codes=tuple(extracted.port_codes),
        keywords=tuple(extracted.keywords),
        extraction_metadata=metadata,
    )


def find_related_events(
    target: RelatedEventCandidate,
    candidates: Sequence[RelatedEventCandidate],
    *,
    limit: int = 5,
    min_score: int = 2,
) -> list[RelatedEventMatch]:
    """Group related events by shared ports, countries, keywords, and category.

    Scoring is intentionally transparent and deterministic:
    shared port = +3, shared country = +2, shared keyword = +1 (each),
    same category = +1. Similarity is ``min(1, score / 8)``.
    """
    target_ports = set(target.port_codes)
    target_countries = set(target.countries)
    target_keywords = set(target.keywords)
    matches: list[RelatedEventMatch] = []
    for cand in candidates:
        if cand.event_id == target.event_id:
            continue
        score = 0
        reasons: list[str] = []
        shared_ports = sorted(target_ports & set(cand.port_codes))
        for port in shared_ports:
            score += 3
            reasons.append(f"shared_port:{port}")
        shared_countries = sorted(target_countries & set(cand.countries))
        for country in shared_countries:
            score += 2
            reasons.append(f"shared_country:{country}")
        shared_keywords = sorted(target_keywords & set(cand.keywords))
        for keyword in shared_keywords:
            score += 1
            reasons.append(f"shared_keyword:{keyword}")
        if target.category == cand.category and target.category:
            score += 1
            reasons.append(f"same_category:{target.category}")
        if score < min_score:
            continue
        similarity = min(Decimal("1"), Decimal(score) / Decimal(8)).quantize(Decimal("0.0001"))
        matches.append(
            RelatedEventMatch(
                event_id=cand.event_id,
                title=cand.title,
                category=cand.category,
                severity=cand.severity,
                similarity=similarity,
                reasons=tuple(reasons),
                retrieved_at=cand.retrieved_at,
            )
        )
    matches.sort(
        key=lambda m: (
            -m.similarity,
            -(m.retrieved_at.timestamp() if m.retrieved_at is not None else 0.0),
            m.event_id,
        )
    )
    return matches[:limit]
