"""Qualification Cycle 2 tests: durable checkpoints, fail-closed RLS, DB rate limit, load & RTO."""

from __future__ import annotations

import asyncio
import os
import statistics
import subprocess
import time
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from langgraph.types import Command
from sqlalchemy import text

from tradeshock_agent_runtime.graph import (
    InvestigationSkeletonState,
    build_investigation_skeleton_graph,
)
from tradeshock_agent_runtime.postgres_checkpointer import PostgresCheckpointSaver
from tradeshock_api.main import create_app
from tradeshock_contracts.config import AppSettings, Environment
from tradeshock_database.rate_limit import consume_rate_limit
from tradeshock_database.session import create_database_handle

PG_URL = os.getenv("TEST_POSTGRES_URL")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not PG_URL, reason="TEST_POSTGRES_URL not set"),
]


class _DurableFactory:
    def __init__(self, dsn: str) -> None:
        self._dsn = dsn

    def create(self) -> PostgresCheckpointSaver:
        return PostgresCheckpointSaver(self._dsn)


def _pg_settings() -> AppSettings:
    assert PG_URL is not None
    return AppSettings(
        environment=Environment.TEST,
        embedding_backend="hash",
        database_url=PG_URL,
        session_secret="cycle2-session-secret-at-least-32-characters-000",  # type: ignore[arg-type]
        argon2_time_cost=1,
        argon2_memory_cost_kib=8192,
        db_connect_timeout_seconds=5.0,
    )


def test_durable_langgraph_checkpoint_survives_saver_restart() -> None:
    assert PG_URL is not None
    thread_id = f"durable-{uuid4()}"
    cfg = {"configurable": {"thread_id": thread_id}}

    # Instance 1: invoke until human approval interrupt, then drop graph/saver completely.
    graph_1 = build_investigation_skeleton_graph(checkpointer_factory=_DurableFactory(PG_URL))
    state = InvestigationSkeletonState(
        tenant_id=uuid4(),
        correlation_id="cid-durable-1",
        event_summary="Kaohsiung disruption requiring approval",
        requires_llm=True,
        requires_human_approval=True,
    )
    first = graph_1.invoke(state, config=cfg, version="v2")  # type: ignore[arg-type]
    assert len(first.interrupts) == 1
    del graph_1

    # Instance 2 (simulating fresh API/worker restart): resume strictly from PostgreSQL.
    graph_2 = build_investigation_skeleton_graph(checkpointer_factory=_DurableFactory(PG_URL))
    resumed = graph_2.invoke(Command(resume=True), config=cfg, version="v2")  # type: ignore[arg-type]
    status = resumed.value["status"] if isinstance(resumed.value, dict) else resumed.value.status
    assert status == "approved", f"Expected approved after durable resume, got {status}"


async def test_fail_closed_postgresql_rls_enforced_for_app_role() -> None:
    cfg = _pg_settings()
    db = create_database_handle(cfg.async_database_url, connect_timeout_seconds=5.0)
    try:
        app = create_app(settings=cfg, db_handle=db)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            ids: list[str] = []
            for label in ("rlsa", "rlsb"):
                stamp = str(uuid4())[:8]
                reg = await client.post(
                    "/api/v1/auth/register",
                    json={
                        "tenant_name": f"RLS {label}",
                        "tenant_slug": f"{label}-{stamp}",
                        "email": f"{label}-{stamp}@example.com",
                        "display_name": label,
                        "password": "StrongRlsPassword!123",
                    },
                )
                assert reg.status_code == 201
                hdr = {"Authorization": f"Bearer {reg.json()['access_token']}"}
                ids.append(reg.json()["user"]["tenant_id"])
                sup = await client.post(
                    "/api/v1/suppliers",
                    headers=hdr,
                    json={"name": f"Sup-{label}", "country_code": "TW", "is_synthetic": True},
                )
                assert sup.status_code == 201

        tenant_a, tenant_b = ids
        async with db.engine.begin() as conn:
            await conn.execute(
                text(
                    """
                    DO $$
                    BEGIN
                        IF NOT EXISTS (
                            SELECT 1 FROM pg_roles WHERE rolname = 'tradeshock_rls_probe'
                        )
                        THEN
                            CREATE ROLE tradeshock_rls_probe NOINHERIT;
                        END IF;
                    END $$;
                    """
                )
            )
            await conn.execute(text("GRANT USAGE ON SCHEMA business TO tradeshock_rls_probe"))
            await conn.execute(
                text("GRANT SELECT, INSERT ON business.suppliers TO tradeshock_rls_probe")
            )

        async with db.engine.begin() as conn:
            await conn.execute(text("SET LOCAL ROLE tradeshock_rls_probe"))
            # Fail-closed check: unset tenant returns ZERO rows.
            unset_count = (
                await conn.execute(text("SELECT count(*) FROM business.suppliers"))
            ).scalar_one()
            assert unset_count == 0, f"RLS leaked rows when tenant unset: {unset_count}"

            # Tenant A sees strictly Tenant A's rows.
            await conn.execute(
                text("SELECT set_config('app.current_tenant_id', :tid, true)"),
                {"tid": tenant_a},
            )
            rows_a = (
                (await conn.execute(text("SELECT tenant_id::text FROM business.suppliers")))
                .scalars()
                .all()
            )
            assert rows_a and all(r == tenant_a for r in rows_a)

            # Tenant B sees strictly Tenant B's rows.
            await conn.execute(
                text("SELECT set_config('app.current_tenant_id', :tid, true)"),
                {"tid": tenant_b},
            )
            rows_b = (
                (await conn.execute(text("SELECT tenant_id::text FROM business.suppliers")))
                .scalars()
                .all()
            )
            assert rows_b and all(r == tenant_b for r in rows_b)
    finally:
        await db.dispose()


async def test_db_backed_distributed_rate_limit_persists() -> None:
    cfg = _pg_settings()
    db = create_database_handle(cfg.async_database_url, connect_timeout_seconds=5.0)
    try:
        key = f"rl-test-{uuid4()}"
        async with db.session_factory() as s1:
            assert await consume_rate_limit(s1, bucket_key=key, max_attempts=3, window_seconds=60)
            assert await consume_rate_limit(s1, bucket_key=key, max_attempts=3, window_seconds=60)
            assert await consume_rate_limit(s1, bucket_key=key, max_attempts=3, window_seconds=60)
        # Fresh session simulates a second API replica seeing the same persisted counter.
        async with db.session_factory() as s2:
            allowed = await consume_rate_limit(
                s2, bucket_key=key, max_attempts=3, window_seconds=60
            )
            assert allowed is False
    finally:
        await db.dispose()


async def test_concurrent_load_profile_and_db_restart_rto() -> None:
    cfg = _pg_settings()
    db = create_database_handle(cfg.async_database_url, connect_timeout_seconds=5.0)
    try:
        app = create_app(settings=cfg, db_handle=db)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            stamp = str(uuid4())[:8]
            reg = await client.post(
                "/api/v1/auth/register",
                json={
                    "tenant_name": "Load Test Tenant",
                    "tenant_slug": f"load-{stamp}",
                    "email": f"load-{stamp}@example.com",
                    "display_name": "Load Tester",
                    "password": "StrongLoadPassword!123",
                },
            )
            assert reg.status_code == 201
            hdr = {"Authorization": f"Bearer {reg.json()['access_token']}"}
            assert (
                await client.post("/api/v1/imports/seed-synthetic-demo", headers=hdr)
            ).status_code == 201

            # 120 concurrent mixed read/health requests.
            latencies_ms: list[float] = []

            async def _hit(path: str) -> int:
                t0 = time.perf_counter()
                r = await client.get(path, headers=hdr)
                latencies_ms.append((time.perf_counter() - t0) * 1000.0)
                return r.status_code

            paths = ["/api/v1/health/ready", "/api/v1/suppliers", "/api/v1/inventory"] * 40
            codes = await asyncio.gather(*[_hit(p) for p in paths])
            assert all(c == 200 for c in codes), f"Unexpected codes under load: {set(codes)}"
            latencies_ms.sort()
            p50 = statistics.median(latencies_ms)
            p95 = latencies_ms[int(len(latencies_ms) * 0.95) - 1]
            p99 = latencies_ms[-1]
            print(f"\nLOAD_PROFILE n=120 mixed: p50={p50:.2f}ms p95={p95:.2f}ms p99={p99:.2f}ms")

            # PostgreSQL container restart recovery & RTO measurement (optional opt-in).
            container = os.getenv("TEST_RESTART_CONTAINER")
            if container:
                t_restart = time.perf_counter()
                subprocess.run(["docker", "restart", container], check=True)
                recovered = False
                for _ in range(30):
                    r = await client.get("/api/v1/health/ready")
                    if r.status_code == 200:
                        recovered = True
                        break
                    await asyncio.sleep(0.25)
                rto_s = time.perf_counter() - t_restart
                print(f"\nDB_RESTART_RTO={rto_s:.2f}s recovered={recovered}")
                assert recovered is True
                sups = await client.get("/api/v1/suppliers", headers=hdr)
                assert sups.status_code == 200
                assert len(sups.json()) == 3
            assert p95 < 1500.0
    finally:
        await db.dispose()
