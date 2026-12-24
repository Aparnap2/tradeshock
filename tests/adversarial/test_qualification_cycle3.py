"""Qualification Cycle 3: API-wired durable checkpoints, DB rate limit, and RLS context."""

from __future__ import annotations

import os
from datetime import UTC, datetime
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
        embedding_backend="hash",
        database_url=PG_URL,
        session_secret="cycle3-session-secret-at-least-32-characters-000",  # type: ignore[arg-type]
        argon2_time_cost=1,
        argon2_memory_cost_kib=8192,
        db_connect_timeout_seconds=5.0,
    )


async def test_api_auth_rate_limit_persists_across_app_restarts() -> None:
    assert PG_URL is not None
    handle = create_database_handle(PG_URL, connect_timeout_seconds=5.0)
    try:
        async with handle.session_factory() as session:
            await session.execute(
                text(
                    "DELETE FROM observability.rate_limit_buckets "
                    "WHERE bucket_key LIKE '%:/api/v1/auth/login'"
                )
            )
            await session.commit()

        # Pre-seed bucket at limit-1 to test cross-instance persistence without 30 Argon2 hashes.
        async with handle.session_factory() as session:
            await session.execute(
                text(
                    "INSERT INTO observability.rate_limit_buckets "
                    "(bucket_key, window_start, attempt_count) "
                    "VALUES ('127.0.0.1:/api/v1/auth/login', :now, 29)"
                ),
                {"now": datetime.now(UTC)},
            )
            await session.commit()

        app_a = create_app(settings=_pg_settings(), db_handle=handle)
        app_b = create_app(settings=_pg_settings(), db_handle=handle)

        async with AsyncClient(transport=ASGITransport(app=app_a), base_url="http://test") as ca:
            r1 = await ca.post(
                "/api/v1/auth/login",
                json={"email": "nobody@example.com", "password": "WrongPassword123!"},
            )
        assert r1.status_code == 401

        # Separate app instance (simulating restart / replica) must see count=30 and return 429.
        async with AsyncClient(transport=ASGITransport(app=app_b), base_url="http://test") as cb:
            r2 = await cb.post(
                "/api/v1/auth/login",
                json={"email": "nobody@example.com", "password": "WrongPassword123!"},
            )
        assert r2.status_code == 429

        async with handle.session_factory() as session:
            await session.execute(
                text(
                    "DELETE FROM observability.rate_limit_buckets "
                    "WHERE bucket_key = '127.0.0.1:/api/v1/auth/login'"
                )
            )
            await session.commit()
    finally:
        await handle.dispose()


async def test_api_investigation_persists_durable_langgraph_checkpoint() -> None:
    assert PG_URL is not None
    handle = create_database_handle(PG_URL, connect_timeout_seconds=5.0)
    app = create_app(settings=_pg_settings(), db_handle=handle)
    slug = f"c3-{uuid4().hex[:8]}"
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            reg = await client.post(
                "/api/v1/auth/register",
                json={
                    "tenant_name": "Cycle 3 Corp",
                    "tenant_slug": slug,
                    "email": f"{slug}@example.com",
                    "display_name": "Cycle 3 Owner",
                    "password": "StrongPassword!2026",
                },
            )
            assert reg.status_code == 201
            token = reg.json()["access_token"]
            headers = {"Authorization": f"Bearer {token}"}

            seed = await client.post("/api/v1/imports/seed-synthetic-demo", headers=headers)
            assert seed.status_code == 201

            ev = await client.post(
                "/api/v1/events/ingest",
                headers=headers,
                json={
                    "title": f"Kaohsiung port shutdown {slug}",
                    "body": "Synthetic disruption affecting TWKHH shipments.",
                    "severity": "high",
                    "is_synthetic": True,
                },
            )
            assert ev.status_code == 201
            event_id = ev.json()["id"]

            inv = await client.post(
                "/api/v1/investigations",
                headers=headers,
                json={"event_id": event_id, "include_conflict_demo": True},
            )
            assert inv.status_code == 201
            thread_id = inv.json()["thread_id"]

        async with handle.session_factory() as session:
            count = (
                await session.execute(
                    text(
                        "SELECT COUNT(*) FROM investigations.langgraph_checkpoints "
                        "WHERE thread_id = :tid"
                    ),
                    {"tid": thread_id},
                )
            ).scalar_one()
        assert int(count) >= 1
    finally:
        await handle.dispose()
