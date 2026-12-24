"""v0.3 PostgreSQL 16 integration: persistent cross-source event corroboration."""

from __future__ import annotations

import os
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from tradeshock_api.main import create_app
from tradeshock_contracts.config import AppSettings, Environment
from tradeshock_database.session import create_database_handle

PG_URL = os.getenv("TEST_POSTGRES_URL")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not PG_URL, reason="TEST_POSTGRES_URL not set"),
]


def _pg_settings() -> AppSettings:
    assert PG_URL is not None
    return AppSettings(
        environment=Environment.TEST,
        database_url=PG_URL,
        embedding_backend="local",
        session_secret="pg-int-test-session-secret-at-least-32-chars-00",  # type: ignore[arg-type]
        argon2_time_cost=1,
        argon2_memory_cost_kib=8192,
        db_connect_timeout_seconds=5.0,
    )


async def _register(client: AsyncClient) -> tuple[dict[str, str], str]:
    stamp = str(uuid4())[:8]
    slug = f"pg-v03c-{stamp}"
    res = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": f"PG Corrob {stamp}",
            "tenant_slug": slug,
            "email": f"pgc-{stamp}@example.com",
            "display_name": "PG Owner",
            "password": "StrongPgPassword!123",
        },
    )
    assert res.status_code == 201, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}, slug


async def test_pg_corroboration_rows_survive_and_are_tenant_scoped() -> None:
    cfg = _pg_settings()
    db = create_database_handle(cfg.async_database_url, connect_timeout_seconds=5.0)
    try:
        app = create_app(settings=cfg, db_handle=db)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            hdr, _slug = await _register(client)

            first = await client.post(
                "/api/v1/events/ingest",
                headers=hdr,
                json={
                    "title": "Kaohsiung port shutdown disrupts TWKHH cargo",
                    "body": (
                        "Major berth closure at Kaohsiung port in Taiwan blocks outbound "
                        "container shipments."
                    ),
                    "severity": "high",
                    "source_url": "https://www.reuters.com/world/kaohsiung-closure",
                },
            )
            assert first.status_code == 201, first.text
            event_id = first.json()["id"]

            second = await client.post(
                "/api/v1/events/ingest",
                headers=hdr,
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
            assert second.json()["id"] == event_id
            assert second.json()["corroboration_status"] == "corroborated"
            assert second.json()["independent_source_count"] == 2
            assert second.json()["corroboration_score"] == "0.7500"

            async with db.session_factory() as session:
                event_row = (
                    await session.execute(
                        text(
                            "SELECT corroboration_status, independent_source_count, "
                            "corroboration_score FROM events.events "
                            "WHERE id = CAST(:id AS uuid)"
                        ),
                        {"id": event_id},
                    )
                ).one()
                assert event_row.corroboration_status == "corroborated"
                assert event_row.independent_source_count == 2
                assert float(event_row.corroboration_score) == pytest.approx(0.75)

                rows = (
                    await session.execute(
                        text(
                            "SELECT source_key, source_domain, match_kind, similarity_score "
                            "FROM events.event_corroborations "
                            "WHERE event_id = CAST(:id AS uuid) ORDER BY source_key"
                        ),
                        {"id": event_id},
                    )
                ).all()
            assert [(r.source_key, r.source_domain) for r in rows] == [
                ("domain:apnews.com", "apnews.com"),
                ("domain:reuters.com", "reuters.com"),
            ]
            kinds = {r.source_domain: r.match_kind for r in rows}
            assert kinds == {"reuters.com": "origin", "apnews.com": "near_duplicate"}
            assert all(float(r.similarity_score) > 0.4 for r in rows)
    finally:
        await db.dispose()
