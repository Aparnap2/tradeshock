"""Unit tests for startup configuration validation and pure domain helpers."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError

from tradeshock_contracts.config import AppSettings, Environment
from tradeshock_domain.auth import AuthContext, Role, has_permission, require_role
from tradeshock_domain.errors import AuthorizationError
from tradeshock_domain.idempotency import compute_payload_hash, compute_token_hash


def test_config_rejects_invalid_database_scheme() -> None:
    with pytest.raises(ValidationError):
        AppSettings(database_url="mysql://user:pass@localhost/db")


def test_config_rejects_short_session_secret() -> None:
    with pytest.raises(ValidationError):
        AppSettings(session_secret="short-secret")  # type: ignore[arg-type]


def test_config_production_requires_secure_cookie_and_non_default_secret() -> None:
    with pytest.raises(ValidationError):
        AppSettings(
            environment=Environment.PRODUCTION,
            session_secret="dev-only-insecure-secret-change-before-production-0000",  # type: ignore[arg-type]
            session_cookie_secure=True,
        )
    with pytest.raises(ValidationError):
        AppSettings(
            environment=Environment.PRODUCTION,
            session_secret="a" * 40,  # type: ignore[arg-type]
            session_cookie_secure=False,
        )


def test_config_normalizes_optional_urls_and_models() -> None:
    cfg = AppSettings(
        _env_file=None,  # type: ignore[call-arg]
        llm_base_url="  ",
        llm_model="",
        embedding_base_url="http://localhost:11434/",
        embedding_model=" nomic-embed-text ",
        cors_origins="http://a.test, http://b.test ",
    )
    assert cfg.llm_base_url is None
    assert cfg.llm_model is None
    assert cfg.embedding_base_url == "http://localhost:11434"
    assert cfg.embedding_model == "nomic-embed-text"
    assert cfg.cors_origin_list == ["http://a.test", "http://b.test"]


def test_config_rejects_invalid_log_level_and_optional_url() -> None:
    with pytest.raises(ValidationError):
        AppSettings(log_level="TRACE")
    with pytest.raises(ValidationError):
        AppSettings(llm_base_url="ftp://example.com")
    with pytest.raises(ValidationError):
        AppSettings(groq_base_url="ftp://groq.example")


def test_role_hierarchy_and_require_role() -> None:
    assert has_permission(Role.OWNER, Role.ADMIN) is True
    assert has_permission(Role.ANALYST, Role.VIEWER) is True
    assert has_permission(Role.VIEWER, Role.ADMIN) is False

    ctx = AuthContext(
        user_id=uuid4(),
        email="viewer@acme.test",
        tenant_id=uuid4(),
        tenant_name="Acme",
        role=Role.VIEWER,
        session_id=uuid4(),
        correlation_id="corr-1",
    )
    with pytest.raises(AuthorizationError):
        require_role(ctx, Role.ADMIN)


def test_payload_and_token_hashing_are_deterministic() -> None:
    h1 = compute_payload_hash({"b": 2, "a": 1})
    h2 = compute_payload_hash({"a": 1, "b": 2})
    assert h1 == h2
    assert h1 != compute_payload_hash(b"different")
    assert compute_payload_hash("abc") == compute_payload_hash(b"abc")
    assert len(compute_token_hash("opaque-token")) == 64
    assert isinstance(datetime.now(UTC), datetime)
