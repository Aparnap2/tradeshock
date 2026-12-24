"""Unit & API contract tests for auth, tenant isolation, RBAC, audit, and idempotency."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from tests.unit.db_helpers import make_sqlite_test_db

from tradeshock_api.auth import LocalAuthProvider
from tradeshock_api.main import create_app
from tradeshock_contracts.api import UsageRecordInput
from tradeshock_contracts.config import AppSettings, Environment
from tradeshock_database.models import (
    AuditEventModel,
    MembershipModel,
    SessionModel,
    TenantModel,
    UserModel,
)
from tradeshock_database.repositories import (
    AuditRepository,
    IdempotencyRepository,
    UsageRepository,
)
from tradeshock_domain.auth import Role
from tradeshock_domain.errors import IdempotencyConflictError

_make_sqlite_db = make_sqlite_test_db


def _test_settings() -> AppSettings:
    return AppSettings(
        environment=Environment.TEST,
        embedding_backend="hash",
        database_url="sqlite+aiosqlite:///:memory:",
        session_secret="test-secret-value-at-least-32-characters-long",  # type: ignore[arg-type]
        session_cookie_secure=False,
        argon2_time_cost=1,
        argon2_memory_cost_kib=8192,
        argon2_parallelism=1,
    )


async def test_health_live_ready_and_correlation_id() -> None:
    db = await _make_sqlite_db()
    try:
        app = create_app(settings=_test_settings(), db_handle=db)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            live = await client.get("/api/v1/health/live", headers={"X-Correlation-ID": "cid-42"})
            assert live.status_code == 200
            assert live.headers["X-Correlation-ID"] == "cid-42"

            ready = await client.get("/api/v1/health/ready")
            assert ready.status_code == 200
            assert ready.json()["components"][0]["status"] == "healthy"
            assert ready.headers["X-Correlation-ID"]
    finally:
        await db.dispose()


async def test_auth_register_login_me_logout_and_audit_trail() -> None:
    db = await _make_sqlite_db()
    try:
        settings = _test_settings()
        app = create_app(settings=settings, db_handle=db)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            reg = await client.post(
                "/api/v1/auth/register",
                json={
                    "tenant_name": "Acme Imports",
                    "tenant_slug": "acme-imports",
                    "email": "owner@example.com",
                    "display_name": "Acme Owner",
                    "password": "VeryStrongPassword!123",
                },
            )
            assert reg.status_code == 201
            access_token = reg.json()["access_token"]
            assert settings.session_cookie_name in reg.cookies

            me = await client.get("/api/v1/auth/me")
            assert me.status_code == 200
            assert me.json()["tenant_name"] == "Acme Imports"

            me_bearer = await client.get(
                "/api/v1/auth/me",
                headers={"Authorization": f"Bearer {access_token}"},
                cookies={},
            )
            assert me_bearer.status_code == 200

            admin_ok = await client.get("/api/v1/auth/admin-check")
            assert admin_ok.status_code == 200

            bad_login = await client.post(
                "/api/v1/auth/login",
                json={"email": "owner@example.com", "password": "wrong-password"},
            )
            assert bad_login.status_code == 401

            out = await client.post("/api/v1/auth/logout")
            assert out.status_code == 204

            after_logout = await client.get(
                "/api/v1/auth/me",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            assert after_logout.status_code == 401

        async with db.session_factory() as session:
            sessions = (await session.execute(select(SessionModel))).scalars().all()
            assert all(s.token_hash != "VeryStrongPassword!123" for s in sessions)
            events = (await session.execute(select(AuditEventModel))).scalars().all()
            types = {e.event_type for e in events}
            assert "auth.tenant_registered" in types
            assert "auth.login" in types
            assert "auth.logout" in types
    finally:
        await db.dispose()


async def test_rbac_denial_and_cross_tenant_isolation() -> None:
    db = await _make_sqlite_db()
    try:
        settings = _test_settings()
        app = create_app(settings=settings, db_handle=db)
        async with db.session_factory() as session:
            provider = LocalAuthProvider(session, settings)
            tenant_a = TenantModel(id=uuid4(), name="Tenant A", slug="tenant-a")
            tenant_b = TenantModel(id=uuid4(), name="Tenant B", slug="tenant-b")
            viewer_a = UserModel(
                id=uuid4(),
                email="viewer@a.example.com",
                display_name="Viewer A",
                password_hash=provider.hash_password("StrongPassword!123"),
            )
            session.add_all(
                [
                    tenant_a,
                    tenant_b,
                    viewer_a,
                    MembershipModel(
                        id=uuid4(),
                        tenant_id=tenant_a.id,
                        user_id=viewer_a.id,
                        role=Role.VIEWER.value,
                    ),
                ]
            )
            audit = AuditRepository(session)
            await audit.record(
                event_type="tenant_b.secret",
                outcome="success",
                correlation_id="cid-b",
                tenant_id=tenant_b.id,
            )
            await session.commit()

            tenant_a_audit = await audit.list_for_tenant(tenant_a.id)
            assert tenant_a_audit == []

            idem_a = IdempotencyRepository(session, tenant_a.id)
            first = await idem_a.acquire(scope="events", key="k1", request_hash="hash-1")
            assert first.is_replay is False
            replay = await idem_a.acquire(scope="events", key="k1", request_hash="hash-1")
            assert replay.is_replay is True
            with pytest.raises(IdempotencyConflictError):
                await idem_a.acquire(scope="events", key="k1", request_hash="hash-2")

            usage_repo = UsageRepository(session)
            await usage_repo.record(
                UsageRecordInput(
                    tenant_id=tenant_b.id,
                    correlation_id="cid-u",
                    provider="mock",
                    model="m",
                    operation="chat",
                    input_tokens=1,
                    output_tokens=2,
                    estimated_cost_usd=Decimal("0.00010000"),
                    latency_ms=5,
                )
            )
            await session.commit()
            assert await usage_repo.list_for_tenant(tenant_a.id) == []

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            login = await client.post(
                "/api/v1/auth/login",
                json={"email": "viewer@a.example.com", "password": "StrongPassword!123"},
            )
            assert login.status_code == 200
            denied = await client.get(
                "/api/v1/auth/admin-check",
                headers={"X-Tenant-ID": str(tenant_b.id)},
            )
            assert denied.status_code == 403
            me = await client.get(
                "/api/v1/auth/me",
                headers={"X-Tenant-ID": str(tenant_b.id)},
            )
            assert me.json()["tenant_id"] == str(tenant_a.id)
    finally:
        await db.dispose()


async def test_expired_session_rejected() -> None:
    db = await _make_sqlite_db()
    try:
        settings = _test_settings()
        async with db.session_factory() as session:
            provider = LocalAuthProvider(session, settings)
            pair = await provider.register_tenant_owner(
                tenant_name="Exp",
                tenant_slug="exp-co",
                email="exp@example.com",
                display_name="Exp",
                password="StrongPassword!123",
                correlation_id="cid-exp",
            )
            sess = (
                await session.execute(
                    select(SessionModel).where(SessionModel.id == pair.session_id)
                )
            ).scalar_one()
            sess.expires_at = datetime.now(UTC) - timedelta(seconds=1)
            await session.commit()

            app = create_app(settings=settings, db_handle=db)
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                resp = await client.get(
                    "/api/v1/auth/me",
                    headers={"Authorization": f"Bearer {pair.access_token}"},
                )
                assert resp.status_code == 401
    finally:
        await db.dispose()


async def test_openapi_contract_contains_phase0_routes() -> None:
    db = await _make_sqlite_db()
    try:
        app = create_app(settings=_test_settings(), db_handle=db)
        spec = app.openapi()
        for path in (
            "/api/v1/health/live",
            "/api/v1/health/ready",
            "/api/v1/auth/register",
            "/api/v1/auth/login",
            "/api/v1/auth/logout",
            "/api/v1/auth/me",
            "/api/v1/auth/admin-check",
        ):
            assert path in spec["paths"]
        assert isinstance(db.session_factory(), AsyncSession)
    finally:
        await db.dispose()
