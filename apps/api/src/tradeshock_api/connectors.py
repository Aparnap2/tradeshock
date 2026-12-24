"""Connector HTTP fetching (SSRF-guarded, bounded) and adapter dispatch."""

from __future__ import annotations

import asyncio
import json
from urllib.parse import urljoin

import httpx

from tradeshock_database.lifecycle_models import EventSourceModel
from tradeshock_domain.connectors import (
    RawEventRecord,
    generate_synthetic_events,
    parse_gdelt_articles,
    parse_json_events,
    parse_rss_feed,
)
from tradeshock_domain.security import validate_outbound_url

MAX_RESPONSE_BYTES = 2_000_000
MAX_REDIRECTS = 3
DEFAULT_ATTEMPTS = 3


class ConnectorFetchError(RuntimeError):
    """Raised when an external source cannot be fetched or parsed safely."""


async def fetch_url_text(
    url: str,
    *,
    timeout_seconds: float = 10.0,
    max_bytes: int = MAX_RESPONSE_BYTES,
    max_attempts: int = DEFAULT_ATTEMPTS,
    transport: httpx.AsyncBaseTransport | None = None,
) -> str:
    """Fetch a text response with SSRF validation on every redirect and bounded retries."""
    safe_url = validate_outbound_url(url)
    last_error: Exception | None = None
    attempts = max(1, min(3, max_attempts))
    for attempt in range(attempts):
        try:
            async with httpx.AsyncClient(
                timeout=timeout_seconds,
                follow_redirects=False,
                headers={"User-Agent": "TradeShock-Connector/0.2"},
                transport=transport,
            ) as client:
                current_url = safe_url
                for _ in range(MAX_REDIRECTS + 1):
                    async with client.stream("GET", current_url) as response:
                        if response.status_code in {301, 302, 303, 307, 308}:
                            location = response.headers.get("location")
                            if not location:
                                raise ConnectorFetchError(
                                    "Redirect response missing Location header."
                                )
                            current_url = validate_outbound_url(urljoin(current_url, location))
                            continue
                        if response.status_code in {429, 500, 502, 503, 504}:
                            raise ConnectorFetchError(
                                f"Source returned retryable HTTP {response.status_code}."
                            )
                        if response.status_code >= 400:
                            raise ConnectorFetchError(
                                f"Source returned HTTP {response.status_code}."
                            )
                        chunks: list[bytes] = []
                        total = 0
                        async for chunk in response.aiter_bytes():
                            total += len(chunk)
                            if total > max_bytes:
                                raise ConnectorFetchError(
                                    "Source response exceeds the configured size limit."
                                )
                            chunks.append(chunk)
                        return b"".join(chunks).decode("utf-8", errors="replace")
                raise ConnectorFetchError("Source exceeded maximum redirect depth.")
        except ConnectorFetchError as exc:
            message = str(exc)
            retryable = (
                "retryable" in message
                or "HTTP 429" in message
                or isinstance(exc.__cause__, (httpx.TimeoutException, httpx.ConnectError))
            )
            last_error = exc
            if not retryable or attempt == attempts - 1:
                break
        except (httpx.TimeoutException, httpx.ConnectError, httpx.ReadError) as exc:
            last_error = ConnectorFetchError(
                f"Network error contacting source: {type(exc).__name__}"
            )
            if attempt == attempts - 1:
                break
        except ValueError as exc:
            # DNS failures surface as ValueError with httpx.
            last_error = ConnectorFetchError(
                f"Network error contacting source: {type(exc).__name__}"
            )
            if attempt == attempts - 1:
                break
        await asyncio.sleep(0.05 * (attempt + 1))
    raise ConnectorFetchError(str(last_error or "Source fetch failed."))


def parse_records_for_source(source_type: str, payload: str, *, limit: int) -> list[RawEventRecord]:
    """Parse fetched text according to the source adapter type."""
    if source_type == "rss":
        return parse_rss_feed(payload, limit=limit)
    if source_type == "gdelt":
        try:
            decoded = json.loads(payload)
        except ValueError as exc:
            raise ConnectorFetchError("Source returned invalid JSON.") from exc
        return parse_gdelt_articles(decoded, limit=limit)
    if source_type == "http_json":
        try:
            decoded = json.loads(payload)
        except ValueError as exc:
            raise ConnectorFetchError("Source returned invalid JSON.") from exc
        if isinstance(decoded, dict) and "articles" in decoded:
            return parse_gdelt_articles(decoded, limit=limit)
        return parse_json_events(decoded, limit=limit)
    raise ConnectorFetchError(f"Source type '{source_type}' is not a fetchable connector.")


async def fetch_source_records(
    source: EventSourceModel,
    *,
    limit: int,
    sequence: int,
    timeout_seconds: float,
) -> list[RawEventRecord]:
    """Fetch or synthesize raw event records for a tenant source."""
    if source.source_type == "synthetic":
        return generate_synthetic_events(
            str(source.id), source.name, count=min(limit, 3), sequence=sequence
        )
    if source.source_type == "manual":
        raise ConnectorFetchError("Manual sources do not support sync; use /events/ingest.")
    if not source.endpoint_url:
        raise ConnectorFetchError("Source has no endpoint_url configured.")
    config = source.connector_config if isinstance(source.connector_config, dict) else {}
    payload = await fetch_url_text(
        source.endpoint_url,
        timeout_seconds=timeout_seconds,
        max_bytes=int(config.get("max_bytes", MAX_RESPONSE_BYTES)),
    )
    try:
        return parse_records_for_source(source.source_type, payload, limit=limit)
    except ValueError as exc:
        raise ConnectorFetchError(str(exc)) from exc
