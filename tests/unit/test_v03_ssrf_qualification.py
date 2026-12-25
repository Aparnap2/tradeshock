"""Adversarial DNS & SSRF qualification tests (including NAT64 / IPv4-mapped IPv6)."""

from __future__ import annotations

import socket
from unittest.mock import patch

import httpx
import pytest

from tradeshock_api.connectors import ConnectorFetchError, fetch_url_text
from tradeshock_domain.errors import AuthorizationError
from tradeshock_domain.security import validate_outbound_url


def _fake_addrinfo(ip: str) -> list[tuple[object, ...]]:
    family = socket.AF_INET6 if ":" in ip else socket.AF_INET
    return [(family, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", (ip, 0))]


def test_nat64_public_ipv4_is_allowed() -> None:
    # 64:ff9b::68c5:2f7c wraps public IPv4 104.197.47.124 (api.gdeltproject.org).
    with patch("socket.getaddrinfo", return_value=_fake_addrinfo("64:ff9b::68c5:2f7c")):
        assert (
            validate_outbound_url("https://api.gdeltproject.org/api/v2/doc/doc")
            == "https://api.gdeltproject.org/api/v2/doc/doc"
        )


@pytest.mark.parametrize(
    "bad_ip",
    [
        "127.0.0.1",
        "10.0.0.1",
        "172.16.0.5",
        "192.168.1.1",
        "169.254.169.254",
        "0.0.0.0",  # noqa: S104 - intentional SSRF test vector
        "::1",
        "::",
        "fc00::1",
        "::ffff:127.0.0.1",
        "::ffff:10.0.0.1",
        "::ffff:169.254.169.254",
        "64:ff9b::7f00:1",  # NAT64 -> 127.0.0.1
        "64:ff9b::0a00:1",  # NAT64 -> 10.0.0.1
        "64:ff9b::a9fe:a9fe",  # NAT64 -> 169.254.169.254
        "64:ff9b::c0a8:101",  # NAT64 -> 192.168.1.1
    ],
)
def test_ssrf_blocks_resolved_private_loopback_metadata_and_nat64(bad_ip: str) -> None:
    with (
        patch("socket.getaddrinfo", return_value=_fake_addrinfo(bad_ip)),
        pytest.raises(AuthorizationError),
    ):
        validate_outbound_url("https://evil.example/feed")


@pytest.mark.parametrize(
    "bad_url",
    [
        "file:///etc/passwd",
        "ftp://example.com/feed",
        "https://user:pass@example.com/feed",
        "http://localhost:8000/api/v1/health/live",
        "http://metadata.google.internal/computeMetadata/v1/",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]/secret",
        "http://[::ffff:127.0.0.1]/secret",
        "http://[64:ff9b::7f00:1]/secret",
        "http://internal.service.local/data",
    ],
)
def test_ssrf_blocks_direct_malicious_urls(bad_url: str) -> None:
    with pytest.raises(AuthorizationError):
        validate_outbound_url(bad_url)


async def test_redirect_to_internal_ip_is_blocked_before_following() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "public.example":
            return httpx.Response(302, headers={"Location": "http://169.254.169.254/latest/"})
        raise AssertionError("Must never follow redirect to metadata IP")

    with (
        patch("socket.getaddrinfo", return_value=_fake_addrinfo("93.184.216.34")),
        pytest.raises((AuthorizationError, ConnectorFetchError)),
    ):
        await fetch_url_text(
            "https://public.example/rss",
            transport=httpx.MockTransport(handler),
            max_attempts=1,
        )
