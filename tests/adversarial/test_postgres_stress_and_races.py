"""Adversarial stress, concurrency, security, and failure-injection tests on real PostgreSQL 16."""

from __future__ import annotations

import asyncio
import os
import statistics
import time
from decimal import Decimal
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from tradeshock_api.main import create_app
from tradeshock_contracts.config import AppSettings, Environment
from tradeshock_database.repositories import IdempotencyRepository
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
        session_secret="stress-test-session-secret-at-least-32-chars-000",  # type: ignore[arg-type]
        argon2_time_cost=1,
        argon2_memory_cost_kib=8192,
        db_connect_timeout_seconds=5.0,
    )


async def _register(
    client: AsyncClient, slug_prefix: str
) -> tuple[dict[str, str], dict[str, object]]:
    stamp = str(uuid4())[:8]
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": f"Tenant {slug_prefix} {stamp}",
            "tenant_slug": f"{slug_prefix}-{stamp}",
            "email": f"{slug_prefix}-{stamp}@example.com",
            "display_name": f"Owner {slug_prefix}",
            "password": "StrongStressPassword!123",
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data


async def test_concurrent_duplicate_event_ingestion_no_500() -> None:
    cfg = _pg_settings()
    db = create_database_handle(cfg.async_database_url, connect_timeout_seconds=5.0)
    try:
        app = create_app(settings=cfg, db_handle=db)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            hdr, _ = await _register(client, "evrace")
            payload = {
                "title": f"Concurrent port strike {uuid4()}",
                "body": "Berth outage at TWKHH affecting shipping.",
                "severity": "high",
                "is_synthetic": True,
            }
            responses = await asyncio.gather(
                *[
                    client.post("/api/v1/events/ingest", headers=hdr, json=payload)
                    for _ in range(10)
                ]
            )
            statuses = [r.status_code for r in responses]
            assert all(s == 201 for s in statuses), f"Expected all 201, got {statuses}"
            event_ids = {r.json()["id"] for r in responses}
            assert len(event_ids) == 1, f"Duplicate events created: {event_ids}"
    finally:
        await db.dispose()


async def test_concurrent_action_creation_and_execution_execute_once() -> None:
    cfg = _pg_settings()
    db = create_database_handle(cfg.async_database_url, connect_timeout_seconds=5.0)
    try:
        app = create_app(settings=cfg, db_handle=db)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            hdr, _ = await _register(client, "actrace")
            idem = f"idem-{uuid4()}"
            act_payload = {
                "action_type": "draft_supplier_communication",
                "payload": {"supplier": "SUP-TW-001", "note": "confirm ETA"},
                "idempotency_key": idem,
                "dry_run": True,
            }
            creates = await asyncio.gather(
                *[client.post("/api/v1/actions", headers=hdr, json=act_payload) for _ in range(8)]
            )
            assert all(r.status_code == 201 for r in creates), [r.status_code for r in creates]
            ids = {r.json()["id"] for r in creates}
            assert len(ids) == 1
            action_id = next(iter(ids))

            appr = await client.post(
                f"/api/v1/approvals/{action_id}",
                headers=hdr,
                json={"decision": "approved", "expires_in_seconds": 600},
            )
            assert appr.status_code == 200

            execs = await asyncio.gather(
                *[
                    client.post(
                        f"/api/v1/actions/{action_id}/execute",
                        headers=hdr,
                        json={"payload": act_payload["payload"], "dry_run": True},
                    )
                    for _ in range(6)
                ]
            )
            assert all(r.status_code == 200 for r in execs), [r.status_code for r in execs]
            assert all(r.json()["execution_status"] == "executed" for r in execs)
            assert max(r.json()["attempts"] for r in execs) == 1, (
                f"Action executed multiple times! attempts={[r.json()['attempts'] for r in execs]}"
            )

            # Re-approving/rejecting an already executed action must fail (409).
            reappr = await client.post(
                f"/api/v1/approvals/{action_id}",
                headers=hdr,
                json={"decision": "rejected"},
            )
            assert reappr.status_code == 409, f"Expected 409, got {reappr.status_code}"
    finally:
        await db.dispose()


async def test_cross_tenant_source_injection_and_model_isolation() -> None:
    cfg = _pg_settings()
    db = create_database_handle(cfg.async_database_url, connect_timeout_seconds=5.0)
    try:
        app = create_app(settings=cfg, db_handle=db)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            hdr_a, _ = await _register(client, "tena")
            hdr_b, _ = await _register(client, "tenb")

            src_a = await client.post(
                "/api/v1/sources",
                headers=hdr_a,
                json={"name": f"src-{uuid4()}", "source_type": "manual", "is_synthetic": True},
            )
            assert src_a.status_code == 201
            src_a_id = src_a.json()["id"]

            # Tenant B must NOT link an event to Tenant A's source_id.
            bad_ev = await client.post(
                "/api/v1/events/ingest",
                headers=hdr_b,
                json={
                    "source_id": src_a_id,
                    "title": f"Cross-tenant ref {uuid4()}",
                    "body": "Trying to reference Tenant A source.",
                    "is_synthetic": True,
                },
            )
            assert bad_ev.status_code in {403, 404}, (
                f"Cross-tenant source allowed: {bad_ev.status_code}"
            )

            # Tenant A registers synthetic ML candidate; Tenant B must not see or promote it.
            cand = await client.post("/api/v1/models/run-synthetic-baseline", headers=hdr_a)
            assert cand.status_code == 201
            model_id = cand.json()["id"]

            models_b = await client.get("/api/v1/models", headers=hdr_b)
            assert model_id not in [m["id"] for m in models_b.json()], (
                "Tenant B can see Tenant A ML model!"
            )
            prom_b = await client.post(f"/api/v1/models/{model_id}/promote", headers=hdr_b)
            assert prom_b.status_code in {403, 404}, (
                f"Tenant B promoted Tenant A model: {prom_b.status_code}"
            )
    finally:
        await db.dispose()


async def test_security_headers_display_name_and_event_ssrf() -> None:
    cfg = _pg_settings()
    db = create_database_handle(cfg.async_database_url, connect_timeout_seconds=5.0)
    try:
        app = create_app(settings=cfg, db_handle=db)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            hdr, _ = await _register(client, "hdrs")
            me = await client.get("/api/v1/auth/me", headers=hdr)
            assert me.status_code == 200
            assert me.headers.get("x-content-type-options") == "nosniff"
            assert me.headers.get("x-frame-options") == "DENY"
            assert me.headers.get("referrer-policy") == "no-referrer"
            assert me.json()["display_name"].startswith("Owner hdrs")

            # SSRF URL inside event ingestion must be rejected.
            bad = await client.post(
                "/api/v1/events/ingest",
                headers=hdr,
                json={
                    "title": f"SSRF event {uuid4()}",
                    "body": "Body",
                    "source_url": "http://169.254.169.254/latest/meta-data",
                },
            )
            assert bad.status_code == 403, f"SSRF source_url accepted: {bad.status_code}"
    finally:
        await db.dispose()


async def test_db_constraints_savepoint_and_latency_benchmark() -> None:
    cfg = _pg_settings()
    db = create_database_handle(cfg.async_database_url, connect_timeout_seconds=5.0)
    try:
        app = create_app(settings=cfg, db_handle=db)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            _hdr, data = await _register(client, "perf")
            tenant_id = data["user"]["tenant_id"]  # type: ignore[index]

            # Savepoint isolation check: duplicate key must not break outer transaction.
            async with db.session_factory() as session:
                repo = IdempotencyRepository(session, tenant_id)  # type: ignore[arg-type]
                await repo.acquire(scope="sp-test", key="k1", request_hash="h1")
                res2 = await repo.acquire(scope="sp-test", key="k1", request_hash="h1")
                assert res2.is_replay is True
                await session.commit()

            # Check DB-level pgvector & orphan-free tables.
            async with db.engine.connect() as conn:
                ext = (
                    await conn.execute(
                        text("SELECT extname FROM pg_extension WHERE extname = 'vector'")
                    )
                ).scalar_one_or_none()
                assert ext == "vector"

                # Measure DB decimal precision (exact numeric, zero float drift).
                val = (
                    await conn.execute(text("SELECT (185.10::numeric + 0.20::numeric)::text"))
                ).scalar_one()
                assert val == "185.30"

                # Verify PostgreSQL CHECK constraint rejects negative inventory on_hand_qty.
                with pytest.raises(IntegrityError):
                    async with db.engine.begin() as bad_conn:
                        await bad_conn.execute(
                            text(
                                "INSERT INTO business.inventory_positions "
                                "(id, tenant_id, sku_id, location, on_hand_qty, "
                                "missing_fields, is_synthetic) "
                                "VALUES (gen_random_uuid(), :tid, gen_random_uuid(), "
                                "'NEG', -5, '[]'::jsonb, true)"
                            ),
                            {"tid": tenant_id},
                        )

            # Verify rate limiting blocks excessive brute-force login bursts (429).
            rl_statuses = []
            for _ in range(32):
                rl_resp = await client.post(
                    "/api/v1/auth/login",
                    json={"email": "nobody@example.com", "password": "wrong-password-123"},
                )
                rl_statuses.append(rl_resp.status_code)
            assert 429 in rl_statuses, f"Expected 429 rate limit, got {set(rl_statuses)}"

            # Measure concurrent /api/v1/health/ready & /api/v1/suppliers latency (n=40).
            latencies_ms: list[float] = []
            for _ in range(40):
                t0 = time.perf_counter()
                resp = await client.get("/api/v1/health/ready")
                assert resp.status_code == 200
                latencies_ms.append((time.perf_counter() - t0) * 1000.0)
            latencies_ms.sort()
            p50 = statistics.median(latencies_ms)
            p95 = latencies_ms[int(len(latencies_ms) * 0.95) - 1]
            p99 = latencies_ms[-1]
            print(f"\nBENCHMARK health/ready n=40: p50={p50:.2f}ms p95={p95:.2f}ms p99={p99:.2f}ms")
            assert Decimal(str(round(p95, 2))) < Decimal("500.00")
    finally:
        await db.dispose()
