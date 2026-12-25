"""v0.3 cross-source corroboration: source keys, near-duplicates, API and sync."""

from __future__ import annotations

from decimal import Decimal

import pytest
from httpx import ASGITransport, AsyncClient
from tests.unit.db_helpers import make_sqlite_test_db

from tradeshock_api.main import create_app
from tradeshock_contracts.config import AppSettings, Environment
from tradeshock_domain.corroboration import (
    corroboration_score,
    corroboration_status,
    derive_source_key,
    near_duplicate_score,
    quantize_similarity,
    source_domain_from_url,
)

_make_db = make_sqlite_test_db


def _cfg() -> AppSettings:
    return AppSettings(
        environment=Environment.TEST,
        database_url="sqlite+aiosqlite:///:memory:",
        embedding_backend="hash",
        session_secret="test-secret-value-at-least-32-characters-long",  # type: ignore[arg-type]
        argon2_time_cost=1,
        argon2_memory_cost_kib=8192,
    )


async def _register(client: AsyncClient, slug: str, email: str) -> dict[str, str]:
    res = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": f"Tenant {slug}",
            "tenant_slug": slug,
            "email": email,
            "display_name": "Ops Lead",
            "password": "StrongPassword!123",
        },
    )
    assert res.status_code == 201, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_source_domain_and_key_derivation() -> None:
    assert source_domain_from_url("https://www.Reuters.com/world/story") == "reuters.com"
    assert source_domain_from_url("https://apnews.com/article/1") == "apnews.com"
    assert source_domain_from_url(None) is None
    assert source_domain_from_url("   ") is None

    key, domain = derive_source_key(
        source_url="https://www.reuters.com/world/port",
        source_id=None,
        title="t",
        body="b",
    )
    assert key == "domain:reuters.com"
    assert domain == "reuters.com"
    same_key, _ = derive_source_key(
        source_url="https://reuters.com/another-path",
        source_id=None,
        title="other",
        body="other",
    )
    assert same_key == key

    key_no_url, domain_no_url = derive_source_key(
        source_url=None, source_id="source-a", title="t", body="b"
    )
    assert key_no_url == "source:source-a"
    assert domain_no_url is None

    manual_a, _ = derive_source_key(source_url=None, source_id=None, title="A", body="One")
    manual_b, _ = derive_source_key(source_url=None, source_id=None, title="B", body="Two")
    assert manual_a.startswith("manual:")
    assert manual_a != manual_b


def test_near_duplicate_thresholds_and_reliability_scoring() -> None:
    score, qualifies = near_duplicate_score(
        a_title="Kaohsiung port shutdown disrupts TWKHH cargo",
        a_body=(
            "Major berth closure at Kaohsiung port in Taiwan blocks outbound container shipments."
        ),
        a_ports=("TWKHH",),
        a_countries=("TW",),
        b_title="Taiwan Kaohsiung port closes berths halting cargo shipments",
        b_body=(
            "A berth closure at Kaohsiung port in Taiwan halted outbound container "
            "cargo shipments and disrupted operations."
        ),
        b_ports=("TWKHH",),
        b_countries=("TW",),
    )
    assert qualifies is True
    assert score >= 0.55

    # Shared port/country alone must not merge unrelated bulletins.
    false_score, false_qualifies = near_duplicate_score(
        a_title="Synthetic: Kaohsiung port shutdown disrupts TWKHH cargo",
        a_body=(
            "Synthetic fixture only. A major berth closure at the port of Kaohsiung, "
            "Taiwan (TWKHH) halts cargo handling and blocks outbound shipments."
        ),
        a_ports=("TWKHH",),
        a_countries=("TW",),
        b_title="TWKHH congestion bulletin",
        b_body="Container congestion at Kaohsiung port in Taiwan delays freight.",
        b_ports=("TWKHH",),
        b_countries=("TW",),
    )
    assert false_qualifies is False
    assert false_score < 0.55

    assert corroboration_score([]) == Decimal("0.0000")
    assert corroboration_score([Decimal("0.60")]) == Decimal("0.6000")
    combined = corroboration_score([Decimal("0.70"), Decimal("0.80")])
    assert combined == Decimal("0.9400")
    assert combined > Decimal("0.70") and combined > Decimal("0.80")
    assert corroboration_score([Decimal("1.00"), Decimal("1.00")]) == Decimal("1.0000")
    assert corroboration_status(1) == "single_source"
    assert corroboration_status(2) == "corroborated"
    assert quantize_similarity(1.23456) == Decimal("1.0000")
    assert quantize_similarity(-0.2) == Decimal("0.0000")


@pytest.mark.integration
async def test_event_corroboration_api_cross_domain_and_same_domain_dedup() -> None:
    db = await _make_db()
    try:
        app = create_app(settings=_cfg(), db_handle=db)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            hdr_a = await _register(client, "corr-a", "corr-a@example.com")
            hdr_b = await _register(client, "corr-b", "corr-b@example.com")

            first = await client.post(
                "/api/v1/events/ingest",
                headers=hdr_a,
                json={
                    "title": "Kaohsiung port shutdown disrupts TWKHH cargo",
                    "body": (
                        "Major berth closure at Kaohsiung port in Taiwan blocks outbound "
                        "container shipments."
                    ),
                    "severity": "high",
                    "source_url": "https://www.reuters.com/world/kaohsiung-port-closure",
                },
            )
            assert first.status_code == 201, first.text
            first_body = first.json()
            event_id = first_body["id"]
            assert first_body["corroboration_status"] == "single_source"
            assert first_body["independent_source_count"] == 1
            assert first_body["corroboration_score"] == "0.5000"
            assert first_body["duplicate_count"] == 0

            corr = await client.get(f"/api/v1/events/{event_id}/corroborations", headers=hdr_a)
            assert corr.status_code == 200, corr.text
            rows = corr.json()
            assert len(rows) == 1
            assert rows[0]["source_key"] == "domain:reuters.com"
            assert rows[0]["source_domain"] == "reuters.com"
            assert rows[0]["match_kind"] == "origin"
            assert rows[0]["similarity_score"] == "1.0000"

            # Different publication domain covering the same event corroborates it.
            second = await client.post(
                "/api/v1/events/ingest",
                headers=hdr_a,
                json={
                    "title": "Taiwan Kaohsiung port closes berths halting cargo shipments",
                    "body": (
                        "A berth closure at Kaohsiung port in Taiwan halted outbound "
                        "container cargo shipments and disrupted operations."
                    ),
                    "severity": "high",
                    "source_url": "https://apnews.com/article/kaohsiung-berth-closure",
                },
            )
            assert second.status_code == 201, second.text
            second_body = second.json()
            assert second_body["id"] == event_id
            assert second_body["deduplicated"] is True
            assert second_body["corroboration_status"] == "corroborated"
            assert second_body["independent_source_count"] == 2
            assert Decimal(second_body["corroboration_score"]) == Decimal("0.7500")
            assert second_body["corroboration_score"] > "0.5000"
            assert second_body["duplicate_count"] == 1

            # Same-domain repeat increments duplicate count only.
            third = await client.post(
                "/api/v1/events/ingest",
                headers=hdr_a,
                json={
                    "title": "Kaohsiung port shutdown disrupts TWKHH cargo",
                    "body": (
                        "Major berth closure at Kaohsiung port in Taiwan blocks outbound "
                        "container shipments."
                    ),
                    "severity": "high",
                    "source_url": "https://www.reuters.com/world/port-update",
                },
            )
            assert third.status_code == 201, third.text
            third_body = third.json()
            assert third_body["id"] == event_id
            assert third_body["independent_source_count"] == 2
            assert third_body["corroboration_status"] == "corroborated"
            assert third_body["duplicate_count"] == 2

            detail = await client.get(f"/api/v1/events/{event_id}", headers=hdr_a)
            assert detail.status_code == 200, detail.text
            detail_body = detail.json()
            assert detail_body["event"]["corroboration_status"] == "corroborated"
            assert len(detail_body["corroborations"]) == 2
            assert {c["source_domain"] for c in detail_body["corroborations"]} == {
                "reuters.com",
                "apnews.com",
            }
            kinds = {c["source_domain"]: c["match_kind"] for c in detail_body["corroborations"]}
            assert kinds["apnews.com"] == "near_duplicate"
            assert kinds["reuters.com"] == "origin"

            # Cross-tenant isolation for detail and corroboration endpoint.
            assert (
                await client.get(f"/api/v1/events/{event_id}", headers=hdr_b)
            ).status_code == 404
            assert (
                await client.get(f"/api/v1/events/{event_id}/corroborations", headers=hdr_b)
            ).status_code == 404
    finally:
        await db.dispose()


@pytest.mark.integration
async def test_sync_corroborates_same_template_across_configured_sources() -> None:
    db = await _make_db()
    try:
        app = create_app(settings=_cfg(), db_handle=db)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            hdr = await _register(client, "corr-sync", "corr-sync@example.com")
            source_ids = []
            for name in ("Feed One", "Feed Two"):
                src = await client.post(
                    "/api/v1/sources",
                    headers=hdr,
                    json={
                        "name": name,
                        "source_type": "synthetic",
                        "is_synthetic": True,
                        "reliability_score": "0.90",
                    },
                )
                assert src.status_code == 201, src.text
                source_ids.append(src.json()["id"])

            sync1 = await client.post(
                f"/api/v1/sources/{source_ids[0]}/sync", headers=hdr, json={"limit": 1}
            )
            assert sync1.status_code == 200, sync1.text
            body1 = sync1.json()
            assert body1["run"]["accepted_count"] == 1
            assert body1["run"]["corroborated_count"] == 0
            assert body1["run"]["trigger_mode"] == "manual"
            canonical_id = body1["events"][0]["id"]
            assert body1["events"][0]["corroboration_status"] == "single_source"

            sync2 = await client.post(
                f"/api/v1/sources/{source_ids[1]}/sync", headers=hdr, json={"limit": 1}
            )
            assert sync2.status_code == 200, sync2.text
            body2 = sync2.json()
            assert body2["run"]["accepted_count"] == 0
            assert body2["run"]["duplicate_count"] == 1
            assert body2["run"]["corroborated_count"] == 1

            detail = await client.get(f"/api/v1/events/{canonical_id}", headers=hdr)
            assert detail.status_code == 200, detail.text
            detail_event = detail.json()["event"]
            assert detail_event["corroboration_status"] == "corroborated"
            assert detail_event["independent_source_count"] == 2
            assert Decimal(detail_event["corroboration_score"]) == Decimal("0.9900")
            assert len(detail.json()["corroborations"]) == 2
            assert all(
                row["source_key"].startswith("source:") for row in detail.json()["corroborations"]
            )
    finally:
        await db.dispose()
