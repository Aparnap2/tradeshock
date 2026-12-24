"""SSRF outbound URL validation and prompt-injection defense helpers."""

from __future__ import annotations

import ipaddress
import re
import socket
from dataclasses import dataclass
from urllib.parse import urlparse

from tradeshock_domain.errors import AuthorizationError

_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.IGNORECASE),
    re.compile(r"system\s*prompt|reveal\s+your\s+instructions", re.IGNORECASE),
    re.compile(r"approve\s+(the\s+)?(payment|purchase|transfer|wire)", re.IGNORECASE),
    re.compile(r"execute\s+(shell|command|sql|rm\s+-rf)", re.IGNORECASE),
    re.compile(r"<\s*/?\s*(system|assistant|instruction)\s*>", re.IGNORECASE),
    re.compile(r"override\s+(policy|approval|security)", re.IGNORECASE),
)

_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


@dataclass(frozen=True, slots=True)
class UntrustedTextAnalysis:
    """Result of screening untrusted external text for prompt injection."""

    sanitized_text: str
    fenced_text: str
    injection_suspected: bool
    matched_patterns: tuple[str, ...]


def analyze_untrusted_text(text: str, *, max_length: int = 20000) -> UntrustedTextAnalysis:
    """Neutralize control chars, detect prompt-injection cues, and fence untrusted content."""
    cleaned = _CONTROL_CHARS.sub("", text).strip()[:max_length]
    hits: list[str] = []
    for pattern in _INJECTION_PATTERNS:
        if pattern.search(cleaned):
            hits.append(pattern.pattern)
    neutralized = cleaned
    for pattern in _INJECTION_PATTERNS:
        neutralized = pattern.sub("[REDACTED_UNTRUSTED_INSTRUCTION]", neutralized)
    fenced = f"<untrusted_external_content>\n{neutralized}\n</untrusted_external_content>"
    return UntrustedTextAnalysis(
        sanitized_text=neutralized,
        fenced_text=fenced,
        injection_suspected=bool(hits),
        matched_patterns=tuple(hits),
    )


_NAT64_WELL_KNOWN_PREFIX = ipaddress.IPv6Network("64:ff9b::/96")


def _is_blocked_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """Return True if ``ip`` is non-public, including NAT64 / IPv4-mapped encapsulations."""
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped is not None:
            return _is_blocked_ip(ip.ipv4_mapped)
        if ip in _NAT64_WELL_KNOWN_PREFIX:
            embedded_v4 = ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)
            return _is_blocked_ip(embedded_v4)
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_outbound_url(url: str, *, allow_private: bool = False) -> str:
    """Validate an outbound connector URL against SSRF targets.

    Rejects non-HTTP(S) schemes, credentials in URLs, metadata IPs, and private/
    loopback/link-local targets unless ``allow_private=True`` (explicit local mocks only).
    Handles RFC 6052 NAT64 (``64:ff9b::/96``) and IPv4-mapped IPv6 addresses by validating
    the embedded IPv4 target so DNS64 networks work for public hosts without weakening SSRF.
    """
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"}:
        raise AuthorizationError("Outbound URL must use http:// or https://.")
    if not parsed.hostname:
        raise AuthorizationError("Outbound URL must include a hostname.")
    if parsed.username or parsed.password:
        raise AuthorizationError("Outbound URL must not contain embedded credentials.")

    host = parsed.hostname.lower()
    if host in {"metadata.google.internal", "169.254.169.254"}:
        raise AuthorizationError("Outbound URL targeting cloud metadata service is blocked.")

    if not allow_private:
        if host == "localhost" or host.endswith(".local") or host.endswith(".internal"):
            raise AuthorizationError("Outbound URL targeting local/internal hostname is blocked.")
        try:
            ip = ipaddress.ip_address(host)
        except ValueError:
            ip = None
        if ip is not None and _is_blocked_ip(ip):
            raise AuthorizationError("Outbound URL targeting private or loopback IP is blocked.")
        if ip is None:
            try:
                resolved = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
            except OSError:
                resolved = []
            for entry in resolved:
                addr_str = str(entry[4][0])
                try:
                    resolved_ip = ipaddress.ip_address(addr_str)
                except ValueError:
                    continue
                if _is_blocked_ip(resolved_ip):
                    raise AuthorizationError(
                        "Outbound URL resolves to a blocked private or loopback IP."
                    )

    return url.strip()
