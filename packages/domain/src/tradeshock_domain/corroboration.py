"""Deterministic cross-source corroboration, source keys, and reliability scoring."""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from decimal import ROUND_HALF_UP, Decimal
from urllib.parse import urlparse

from tradeshock_domain.normalization import clean_external_text
from tradeshock_domain.rag import tokenize

DEFAULT_RELIABILITY = Decimal("0.50")
CORROBORATED_MIN_SOURCES = 2
NEAR_DUP_MIN_SCORE = 0.55
NEAR_DUP_MIN_JACCARD = 0.35
NEAR_DUP_PORT_MIN_JACCARD = 0.25


def source_domain_from_url(url: str | None) -> str | None:
    """Extract the lowercased publication domain (no leading ``www.``) from a URL."""
    if not url or not url.strip():
        return None
    parsed = urlparse(url.strip())
    host = (parsed.hostname or "").strip().lower().rstrip(".")
    if host.startswith("www."):
        host = host[4:]
    return host or None


def derive_source_key(
    *,
    source_url: str | None,
    source_id: object | None,
    title: str,
    body: str,
) -> tuple[str, str | None]:
    """Return ``(source_key, source_domain)`` used to avoid double-counting a publisher."""
    domain = source_domain_from_url(source_url)
    if domain is not None:
        return f"domain:{domain}", domain
    if source_id is not None:
        return f"source:{source_id}", None
    normalized = clean_external_text(f"{title}\n{body}", max_length=4000).lower()
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]
    return f"manual:{digest}", None


def text_token_jaccard(
    a_title: str,
    a_body: str,
    b_title: str,
    b_body: str,
) -> float:
    """Compute deterministic token-set Jaccard similarity for two event texts."""
    tokens_a = set(tokenize(f"{a_title} {a_body}"))
    tokens_b = set(tokenize(f"{b_title} {b_body}"))
    if not tokens_a or not tokens_b:
        return 0.0
    return len(tokens_a & tokens_b) / len(tokens_a | tokens_b)


def near_duplicate_score(
    *,
    a_title: str,
    a_body: str,
    a_ports: Sequence[str],
    a_countries: Sequence[str],
    b_title: str,
    b_body: str,
    b_ports: Sequence[str],
    b_countries: Sequence[str],
) -> tuple[float, bool]:
    """Score near-duplicate likelihood and whether it clears deterministic thresholds."""
    jaccard = text_token_jaccard(a_title, a_body, b_title, b_body)
    port_overlap = 1.0 if set(a_ports) & set(b_ports) else 0.0
    country_overlap = 1.0 if set(a_countries) & set(b_countries) else 0.0
    score = round(0.60 * jaccard + 0.25 * port_overlap + 0.15 * country_overlap, 4)
    qualifies = jaccard >= NEAR_DUP_MIN_JACCARD or (
        jaccard >= NEAR_DUP_PORT_MIN_JACCARD and port_overlap > 0 and score >= NEAR_DUP_MIN_SCORE
    )
    return score, qualifies


def quantize_similarity(value: float) -> Decimal:
    """Clamp a similarity into [0, 1] and quantize to four decimal places."""
    clamped = max(0.0, min(1.0, float(value)))
    return Decimal(str(clamped)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def corroboration_score(reliabilities: Sequence[Decimal]) -> Decimal:
    """Independent-source confidence: ``1 - product(1 - reliability_i)``."""
    if not reliabilities:
        return Decimal("0.0000")
    miss = Decimal("1")
    for raw in reliabilities:
        value = max(Decimal("0"), min(Decimal("1"), Decimal(str(raw))))
        miss *= Decimal("1") - value
    score = (Decimal("1") - miss).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    return max(Decimal("0.0000"), min(Decimal("1.0000"), score))


def corroboration_status(independent_source_count: int) -> str:
    """Map independent source count to the persisted corroboration status."""
    if independent_source_count >= CORROBORATED_MIN_SOURCES:
        return "corroborated"
    return "single_source"
