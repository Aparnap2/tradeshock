"""M5 unit tests: opt-in grounded live LLM synthesis, citation rejection, fallback, and usage."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from pydantic import SecretStr
from sqlalchemy import select
from tests.unit.db_helpers import make_sqlite_test_db

from tradeshock_agent_runtime.providers import LLMCompletionResult
from tradeshock_api.routes_lifecycle import LiveInvestigationSynthesis, _maybe_live_llm_synthesis
from tradeshock_contracts.config import AppSettings, Environment
from tradeshock_database.lifecycle_models import (
    EventModel,
    EvidenceItemModel,
    InvestigationModel,
)
from tradeshock_database.models import TenantModel, UsageRecordModel
from tradeshock_domain.auth import AuthContext, Role
from tradeshock_domain.errors import BudgetExceededError, ExternalProviderError


def _settings(*, live: bool) -> AppSettings:
    return AppSettings(
        _env_file=None,  # type: ignore[call-arg]
        environment=Environment.TEST,
        database_url="sqlite+aiosqlite:///:memory:",
        session_secret="m5-test-secret-minimum-32-characters-0000000000",  # type: ignore[arg-type]
        agent_live_llm_enabled=live,
        openrouter_api_key=SecretStr("test-key-not-used") if live else None,
        model_name="liquid/lfm-3-1.7b:free" if live else None,
    )


async def _seed_case() -> tuple[
    object, TenantModel, AuthContext, InvestigationModel, EventModel, list[EvidenceItemModel]
]:
    db = await make_sqlite_test_db()
    async with db.session_factory() as session:
        tenant = TenantModel(id=uuid4(), name="M5 Corp", slug=f"m5-{uuid4().hex[:6]}")
        session.add(tenant)
        await session.flush()
        ev = EventModel(
            id=uuid4(),
            tenant_id=tenant.id,
            title="Kaohsiung berth outage",
            body="Berth outage slows container cargo.",
            sanitized_body="Berth outage slows container cargo.",
            category="logistics",
            severity="high",
            fingerprint="f" * 64,
            retrieved_at=datetime.now(UTC),
            is_synthetic=True,
        )
        inv = InvestigationModel(
            id=uuid4(),
            tenant_id=tenant.id,
            event_id=ev.id,
            status="investigating",
            thread_id=f"thr-{uuid4().hex[:6]}",
            budget_tokens=512,
        )
        session.add(ev)
        await session.flush()
        session.add(inv)
        await session.flush()
        e1 = EvidenceItemModel(
            id=uuid4(),
            tenant_id=tenant.id,
            investigation_id=inv.id,
            source_type="event",
            source_ref="event:1",
            excerpt="Kaohsiung port berth closure reported.",
            claim_type="fact",
            reliability_score=Decimal("0.85"),
            content_hash="a" * 64,
        )
        session.add(e1)
        await session.commit()
    ctx = AuthContext(
        user_id=uuid4(),
        email="analyst@example.com",
        tenant_id=tenant.id,
        tenant_name=tenant.name,
        role=Role.ANALYST,
        session_id=uuid4(),
        correlation_id=f"cid-m5-{uuid4().hex[:6]}",
    )
    return db, tenant, ctx, inv, ev, [e1]


async def test_live_llm_disabled_returns_mock_without_calling_provider() -> None:
    db, _tenant, ctx, inv, ev, evidence = await _seed_case()
    try:
        async with db.session_factory() as session:  # type: ignore[attr-defined]
            with patch(
                "tradeshock_api.routes_lifecycle.build_llm_provider_from_settings"
            ) as mock_build:
                summary, mode, tokens, reason, rejected = await _maybe_live_llm_synthesis(
                    session, ctx, _settings(live=False), inv, ev, evidence, "MOCK fallback"
                )
        assert summary == "MOCK fallback"
        assert mode == "MOCK_LLM"
        assert tokens == 0
        assert reason is None
        assert rejected == []
        mock_build.assert_not_called()
    finally:
        await db.dispose()  # type: ignore[attr-defined]


async def test_live_llm_accepts_grounded_citation_and_persists_usage() -> None:
    db, tenant, ctx, inv, ev, evidence = await _seed_case()
    try:
        async with db.session_factory() as session:  # type: ignore[attr-defined]

            class _FakeProvider:
                async def complete_structured(
                    self, **_kwargs: object
                ) -> LLMCompletionResult[LiveInvestigationSynthesis]:
                    from tradeshock_contracts.api import UsageRecordInput

                    sink = _kwargs_sink["sink"]
                    if sink is not None:
                        await sink(
                            UsageRecordInput(
                                tenant_id=tenant.id,
                                correlation_id=ctx.correlation_id,
                                provider="groq",
                                model="qwen/qwen3.8-27b",
                                operation="chat_completion",
                                input_tokens=40,
                                output_tokens=22,
                                estimated_cost_usd=Decimal("0"),
                                latency_ms=310,
                                status="succeeded",
                            )
                        )
                    return LLMCompletionResult(
                        data=LiveInvestigationSynthesis(
                            summary="Verified berth closure impacts outbound cargo.",
                            claim_type="inference",
                            cited_evidence_ids=[str(evidence[0].id)],
                        ),
                        provider="groq",
                        model="qwen/qwen3.8-27b",
                        input_tokens=40,
                        output_tokens=22,
                        estimated_cost_usd=Decimal("0"),
                        latency_ms=310,
                    )

            _kwargs_sink: dict[str, object] = {"sink": None}

            def _factory(_settings_arg: object, *, usage_sink: object = None) -> _FakeProvider:
                _kwargs_sink["sink"] = usage_sink
                return _FakeProvider()

            with patch(
                "tradeshock_api.routes_lifecycle.build_llm_provider_from_settings",
                side_effect=_factory,
            ):
                summary, mode, tokens, reason, rejected = await _maybe_live_llm_synthesis(
                    session, ctx, _settings(live=True), inv, ev, evidence, "MOCK fallback"
                )
            await session.commit()
            rows = (
                (
                    await session.execute(
                        select(UsageRecordModel).where(UsageRecordModel.tenant_id == tenant.id)
                    )
                )
                .scalars()
                .all()
            )
        assert mode == "LIVE_LLM"
        assert summary == "Verified berth closure impacts outbound cargo."
        assert tokens == 62
        assert reason is None
        assert rejected == []
        assert len(rows) == 1
        assert rows[0].provider == "groq"
        assert rows[0].input_tokens == 40
    finally:
        await db.dispose()  # type: ignore[attr-defined]


async def test_live_llm_rejects_fabricated_citation_and_falls_back() -> None:
    db, _tenant, ctx, inv, ev, evidence = await _seed_case()
    try:
        async with db.session_factory() as session:  # type: ignore[attr-defined]
            fake = AsyncMock()
            fake.complete_structured = AsyncMock(
                return_value=LLMCompletionResult(
                    data=LiveInvestigationSynthesis(
                        summary="Unsupported claim citing unknown ID.",
                        claim_type="fact",
                        cited_evidence_ids=["00000000-0000-0000-0000-000000000999"],
                    ),
                    provider="groq",
                    model="qwen/qwen3.8-27b",
                    input_tokens=30,
                    output_tokens=15,
                    estimated_cost_usd=Decimal("0"),
                    latency_ms=250,
                )
            )
            with patch(
                "tradeshock_api.routes_lifecycle.build_llm_provider_from_settings",
                return_value=fake,
            ):
                summary, mode, tokens, reason, rejected = await _maybe_live_llm_synthesis(
                    session, ctx, _settings(live=True), inv, ev, evidence, "MOCK fallback"
                )
        assert mode == "LIVE_LLM_FALLBACK_MOCK"
        assert summary == "MOCK fallback"
        assert tokens == 45
        assert reason is not None and reason.startswith("live_citation_rejected:")
        assert any("fabricated_citation:" in r for r in rejected)
    finally:
        await db.dispose()  # type: ignore[attr-defined]


async def test_live_llm_provider_error_and_budget_exceeded_fall_back_gracefully() -> None:
    db, _tenant, ctx, inv, ev, evidence = await _seed_case()
    try:
        for exc in (ExternalProviderError("upstream 503"), BudgetExceededError("over budget")):
            async with db.session_factory() as session:  # type: ignore[attr-defined]
                fake = AsyncMock()
                fake.complete_structured = AsyncMock(side_effect=exc)
                with patch(
                    "tradeshock_api.routes_lifecycle.build_llm_provider_from_settings",
                    return_value=fake,
                ):
                    summary, mode, tokens, reason, rejected = await _maybe_live_llm_synthesis(
                        session, ctx, _settings(live=True), inv, ev, evidence, "MOCK fallback"
                    )
            assert mode == "LIVE_LLM_FALLBACK_MOCK"
            assert summary == "MOCK fallback"
            assert tokens == 0
            assert reason == f"live_provider_failed:{type(exc).__name__}"
            assert rejected == []
    finally:
        await db.dispose()  # type: ignore[attr-defined]
