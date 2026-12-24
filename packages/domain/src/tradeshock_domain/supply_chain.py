"""Pure supply-chain normalization, deduplication, entity resolution, and quality scoring."""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

_CORPORATE_SUFFIXES = re.compile(
    r"\b(inc|incorporated|llc|ltd|limited|co|corp|corporation|gmbh|plc|sa|bv|pty)\b\.?",
    re.IGNORECASE,
)
_NON_ALNUM = re.compile(r"[^a-z0-9]+")

_UNIT_ALIASES: dict[str, str] = {
    "ea": "unit",
    "each": "unit",
    "pc": "unit",
    "pcs": "unit",
    "unit": "unit",
    "units": "unit",
    "kg": "kg",
    "kgs": "kg",
    "kilogram": "kg",
    "lb": "lb",
    "lbs": "lb",
    "box": "box",
    "boxes": "box",
    "pallet": "pallet",
    "pallets": "pallet",
}

_CURRENCY_CODES = frozenset({"USD", "EUR", "GBP", "JPY", "CNY", "CAD", "MXN", "SGD", "KRW", "INR"})


class Criticality(StrEnum):
    """Supply-chain entity criticality tier."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Substitutability(StrEnum):
    """Ease of replacing a supplier or material."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    SINGLE_SOURCE = "single_source"


def normalize_supplier_name(name: str) -> str:
    """Normalize a supplier legal name for deterministic deduplication."""
    stripped = _CORPORATE_SUFFIXES.sub(" ", name.lower())
    collapsed = _NON_ALNUM.sub(" ", stripped).strip()
    return re.sub(r"\s+", " ", collapsed)


def normalize_country_code(code: str | None) -> str | None:
    """Normalize ISO-2 country code; preserve None explicitly."""
    if code is None or not code.strip():
        return None
    cleaned = code.strip().upper()
    return cleaned if len(cleaned) == 2 and cleaned.isalpha() else None


def normalize_currency_code(currency: str | None) -> str | None:
    """Return validated uppercase ISO-4217 code or None (never default to USD)."""
    if currency is None or not currency.strip():
        return None
    upper = currency.strip().upper()
    return upper if upper in _CURRENCY_CODES else None


def normalize_unit(unit: str | None) -> str | None:
    """Normalize unit-of-measure aliases; preserve None explicitly."""
    if unit is None or not unit.strip():
        return None
    lower = unit.strip().lower()
    return _UNIT_ALIASES.get(lower, lower)


@dataclass(frozen=True, slots=True)
class SupplierMatchCandidate:
    """Existing supplier record evaluated for entity resolution."""

    supplier_id: str
    external_code: str | None
    normalized_name: str
    country_code: str | None


@dataclass(frozen=True, slots=True)
class EntityMatchResult:
    """Result of matching an incoming supplier record against existing candidates."""

    matched_supplier_id: str | None
    confidence: Decimal
    reason: str
    is_ambiguous: bool = False


def resolve_supplier_match(
    *,
    name: str,
    external_code: str | None,
    country_code: str | None,
    candidates: list[SupplierMatchCandidate],
) -> EntityMatchResult:
    """Match an incoming supplier deterministically by code, normalized name, and country."""
    if external_code:
        code_norm = external_code.strip().lower()
        code_hits = [
            c
            for c in candidates
            if c.external_code and c.external_code.strip().lower() == code_norm
        ]
        if len(code_hits) == 1:
            return EntityMatchResult(
                matched_supplier_id=code_hits[0].supplier_id,
                confidence=Decimal("1.00"),
                reason="exact_external_code",
            )
        if len(code_hits) > 1:
            return EntityMatchResult(
                matched_supplier_id=None,
                confidence=Decimal("0.50"),
                reason="ambiguous_external_code",
                is_ambiguous=True,
            )

    norm_name = normalize_supplier_name(name)
    norm_country = normalize_country_code(country_code)
    exact_hits = [c for c in candidates if c.normalized_name == norm_name]
    if len(exact_hits) == 1:
        same_country = norm_country is not None and exact_hits[0].country_code == norm_country
        conf = Decimal("0.95") if same_country else Decimal("0.80")
        reason = "normalized_name_and_country" if same_country else "normalized_name_only"
        return EntityMatchResult(
            matched_supplier_id=exact_hits[0].supplier_id,
            confidence=conf,
            reason=reason,
        )
    if len(exact_hits) > 1:
        country_hits = [c for c in exact_hits if norm_country and c.country_code == norm_country]
        if len(country_hits) == 1:
            return EntityMatchResult(
                matched_supplier_id=country_hits[0].supplier_id,
                confidence=Decimal("0.92"),
                reason="normalized_name_and_country_disambiguated",
            )
        return EntityMatchResult(
            matched_supplier_id=None,
            confidence=Decimal("0.50"),
            reason="ambiguous_normalized_name",
            is_ambiguous=True,
        )

    # Token Jaccard similarity fallback for fuzzy candidate detection (never auto-merged).
    in_tokens = set(norm_name.split())
    best_score = 0.0
    best_candidate: SupplierMatchCandidate | None = None
    for cand in candidates:
        cand_tokens = set(cand.normalized_name.split())
        if not in_tokens or not cand_tokens:
            continue
        union = in_tokens | cand_tokens
        score = len(in_tokens & cand_tokens) / len(union)
        if score > best_score:
            best_score = score
            best_candidate = cand

    if best_candidate is not None and best_score >= 0.5:
        return EntityMatchResult(
            matched_supplier_id=best_candidate.supplier_id,
            confidence=Decimal(f"{best_score:.2f}"),
            reason="token_similarity_review_required",
            is_ambiguous=True,
        )
    return EntityMatchResult(
        matched_supplier_id=None, confidence=Decimal("0.00"), reason="no_match"
    )


@dataclass(frozen=True, slots=True)
class QualityAssessment:
    """Data-quality score and explicit missing-field list."""

    score: Decimal
    missing_fields: tuple[str, ...]
    warnings: tuple[str, ...]


def score_record_quality(
    *,
    required_fields: dict[str, object],
    optional_recommended_fields: dict[str, object] | None = None,
) -> QualityAssessment:
    """Compute a deterministic data-quality score in [0.00, 1.00].

    Required fields carry 80% weight; recommended fields carry 20% weight.
    """
    missing: list[str] = []
    warnings: list[str] = []

    req_items = list(required_fields.items())
    req_present = 0
    for key, val in req_items:
        if val is None or (isinstance(val, str) and not val.strip()):
            missing.append(key)
        else:
            req_present += 1
    req_ratio = (Decimal(req_present) / Decimal(len(req_items))) if req_items else Decimal("1")

    opt_items = list((optional_recommended_fields or {}).items())
    opt_present = 0
    for key, val in opt_items:
        if val is None or (isinstance(val, str) and not val.strip()):
            warnings.append(f"missing_recommended:{key}")
        else:
            opt_present += 1
    opt_ratio = (Decimal(opt_present) / Decimal(len(opt_items))) if opt_items else Decimal("1")

    score = (req_ratio * Decimal("0.80") + opt_ratio * Decimal("0.20")).quantize(Decimal("0.01"))
    return QualityAssessment(
        score=score,
        missing_fields=tuple(missing),
        warnings=tuple(warnings),
    )
