"""Unit and failure-injection tests for LangGraph runtime and LLM provider adapter."""

from __future__ import annotations

import json
from decimal import Decimal
from uuid import uuid4

import httpx
import pytest
from langgraph.types import Command
from pydantic import BaseModel

from tradeshock_agent_runtime.graph import (
    InvestigationSkeletonState,
    build_investigation_skeleton_graph,
)
from tradeshock_agent_runtime.providers import (
    OpenAICompatibleEmbeddingProvider,
    OpenAICompatibleLLMProvider,
    ProviderConfig,
)
from tradeshock_agent_runtime.worker import run_smoke_cycle
from tradeshock_contracts.api import UsageRecordInput
from tradeshock_domain.errors import BudgetExceededError, ExternalProviderError


class DisruptionSummary(BaseModel):
    summary: str
    severity: str


def test_skeleton_graph_deterministic_path_skips_llm() -> None:
    graph = build_investigation_skeleton_graph()
    state = InvestigationSkeletonState(
        tenant_id=uuid4(),
        correlation_id="corr-det-1",
        event_summary="Minor port delay with adequate buffer stock",
        requires_llm=False,
    )
    result = graph.invoke(state, config={"configurable": {"thread_id": "t-det-1"}})  # type: ignore[arg-type]
    assert result["status"] == "deterministic_complete"
    assert result["llm_calls"] == 0
    assert "deterministic_precheck:sufficient_without_llm" in result["findings"]


def test_skeleton_graph_interrupt_and_resume_checkpoint() -> None:
    graph = build_investigation_skeleton_graph()
    config = {"configurable": {"thread_id": "t-approval-1"}}
    state = InvestigationSkeletonState(
        tenant_id=uuid4(),
        correlation_id="corr-app-1",
        event_summary="Supplier plant outage",
        requires_llm=True,
        requires_human_approval=True,
    )
    first = graph.invoke(state, config=config, version="v2")  # type: ignore[arg-type]
    assert len(first.interrupts) == 1

    resumed = graph.invoke(Command(resume=True), config=config, version="v2")  # type: ignore[arg-type]
    status = resumed.value["status"] if isinstance(resumed.value, dict) else resumed.value.status
    findings = (
        resumed.value["findings"] if isinstance(resumed.value, dict) else resumed.value.findings
    )
    assert status == "approved"
    assert "approval_gate:approved" in findings


def test_worker_smoke_cycle_runs_without_temporal_or_llm() -> None:
    output = run_smoke_cycle()
    assert output["status"] == "deterministic_complete"
    assert output["llm_calls"] == 0


async def test_llm_provider_success_and_usage_emission() -> None:
    recorded: list[UsageRecordInput] = []

    async def sink(item: UsageRecordInput) -> None:
        recorded.append(item)

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps({"summary": "Delay expected", "severity": "high"})
                        }
                    }
                ],
                "usage": {"prompt_tokens": 20, "completion_tokens": 10},
            },
        )

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        provider = OpenAICompatibleLLMProvider(
            ProviderConfig(
                base_url="http://mock-llm.local",
                model="test-model",
                input_cost_per_1k_usd=Decimal("0.01"),
                output_cost_per_1k_usd=Decimal("0.02"),
            ),
            usage_sink=sink,
            client=client,
        )
        res = await provider.complete_structured(
            system_prompt="Return JSON",
            user_prompt="Analyze delay",
            response_model=DisruptionSummary,
            correlation_id="corr-llm-1",
            tenant_id=uuid4(),
        )

    assert res.data.severity == "high"
    assert res.input_tokens == 20
    assert res.output_tokens == 10
    assert res.estimated_cost_usd == Decimal("0.00040000")
    assert len(recorded) == 1
    assert recorded[0].status == "succeeded"


async def test_llm_provider_rejects_budget_exceeded_before_dispatch() -> None:
    called = False
    recorded: list[UsageRecordInput] = []

    async def sink(item: UsageRecordInput) -> None:
        recorded.append(item)

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json={})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = OpenAICompatibleLLMProvider(
            ProviderConfig(base_url="http://mock-llm.local", model="m", max_tokens=5),
            usage_sink=sink,
            client=client,
        )
        with pytest.raises(BudgetExceededError):
            await provider.complete_structured(
                system_prompt="x" * 100,
                user_prompt="y" * 100,
                response_model=DisruptionSummary,
                correlation_id="corr-budget",
                token_budget=5,
            )

    assert called is False
    assert recorded[0].status == "budget_exceeded"


@pytest.mark.failure
async def test_llm_provider_retries_503_then_fails_typed() -> None:
    attempts = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        return httpx.Response(503, json={"error": "unavailable"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = OpenAICompatibleLLMProvider(
            ProviderConfig(base_url="http://mock-llm.local", model="m", max_retries=2),
            client=client,
        )
        with pytest.raises(ExternalProviderError):
            await provider.complete_structured(
                system_prompt="s",
                user_prompt="u",
                response_model=DisruptionSummary,
                correlation_id="corr-503",
            )
    assert attempts == 3


@pytest.mark.failure
async def test_llm_provider_rejects_malformed_structured_output() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "{not json"}}]},
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = OpenAICompatibleLLMProvider(
            ProviderConfig(base_url="http://mock-llm.local", model="m"),
            client=client,
        )
        with pytest.raises(ExternalProviderError):
            await provider.complete_structured(
                system_prompt="s",
                user_prompt="u",
                response_model=DisruptionSummary,
                correlation_id="corr-bad-json",
            )


async def test_embedding_provider_parses_vectors() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"data": [{"embedding": [0.1, 0.2, 0.3]}]},
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = OpenAICompatibleEmbeddingProvider(
            ProviderConfig(base_url="http://mock-llm.local", model="embed-1"),
            client=client,
        )
        vecs = await provider.embed(texts=["supplier outage"], correlation_id="corr-emb")
    assert vecs == [[0.1, 0.2, 0.3]]


async def test_fallback_provider_uses_groq_after_primary_failure() -> None:
    from tradeshock_agent_runtime import FallbackLLMProvider

    seen_payloads: list[dict[str, object]] = []

    def primary_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"error": {"message": "rate_limited"}})

    def groq_handler(request: httpx.Request) -> httpx.Response:
        import json

        seen_payloads.append(json.loads(request.content.decode("utf-8")))
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": '{"summary":"Port delay","severity":"high"}',
                        }
                    }
                ],
                "usage": {"prompt_tokens": 12, "completion_tokens": 9},
            },
        )

    async with (
        httpx.AsyncClient(transport=httpx.MockTransport(primary_handler)) as c1,
        httpx.AsyncClient(transport=httpx.MockTransport(groq_handler)) as c2,
    ):
        primary = OpenAICompatibleLLMProvider(
            ProviderConfig(
                base_url="https://openrouter.ai/api",
                model="liquid/lfm-3-1.7b:free",
                provider_name="openrouter",
                max_retries=0,
            ),
            client=c1,
        )
        groq = OpenAICompatibleLLMProvider(
            ProviderConfig(
                base_url="https://api.groq.com/openai",
                model="openai/gpt-oss-120b",
                provider_name="groq",
                max_retries=0,
                use_max_completion_tokens=True,
                reasoning_effort="low",
            ),
            client=c2,
        )
        chain = FallbackLLMProvider([primary, groq])
        res = await chain.complete_structured(
            system_prompt="s",
            user_prompt="u",
            response_model=DisruptionSummary,
            correlation_id="corr-fb",
        )

    assert res.provider == "groq"
    assert res.model == "openai/gpt-oss-120b"
    assert res.data.severity == "high"
    assert "max_completion_tokens" in seen_payloads[0]
    assert "max_tokens" not in seen_payloads[0]
    assert seen_payloads[0]["reasoning_effort"] == "low"


async def test_llm_provider_enforces_budget_on_reported_usage() -> None:
    recorded: list[UsageRecordInput] = []

    async def sink(item: UsageRecordInput) -> None:
        recorded.append(item)

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps({"summary": "Delay expected", "severity": "high"})
                        }
                    }
                ],
                "usage": {"prompt_tokens": 600, "completion_tokens": 100},
            },
        )

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        provider = OpenAICompatibleLLMProvider(
            ProviderConfig(base_url="http://mock-llm.local", model="test-model"),
            usage_sink=sink,
            client=client,
        )
        with pytest.raises(BudgetExceededError):
            await provider.complete_structured(
                system_prompt="Return JSON",
                user_prompt="Analyze delay",
                response_model=DisruptionSummary,
                correlation_id="corr-budget-usage",
                token_budget=512,
            )

    assert len(recorded) == 1
    assert recorded[0].status == "budget_exceeded"
    assert recorded[0].input_tokens == 600
    assert recorded[0].output_tokens == 100


async def test_fallback_provider_propagates_budget_exceeded() -> None:
    from tradeshock_agent_runtime import FallbackLLMProvider

    called_secondary = False

    def secondary_handler(_request: httpx.Request) -> httpx.Response:
        nonlocal called_secondary
        called_secondary = True
        return httpx.Response(200, json={})

    async with httpx.AsyncClient(transport=httpx.MockTransport(secondary_handler)) as client:
        primary = OpenAICompatibleLLMProvider(
            ProviderConfig(base_url="http://p1.local", model="m1", max_retries=0),
            client=client,
        )
        secondary = OpenAICompatibleLLMProvider(
            ProviderConfig(base_url="http://p2.local", model="m2", max_retries=0),
            client=client,
        )
        chain = FallbackLLMProvider([primary, secondary])
        with pytest.raises(BudgetExceededError):
            await chain.complete_structured(
                system_prompt="x" * 200,
                user_prompt="y" * 200,
                response_model=DisruptionSummary,
                correlation_id="corr-budget-fb",
                token_budget=10,
            )
    assert called_secondary is False


async def test_build_llm_provider_from_settings_builds_openrouter_groq_chain() -> None:
    from pydantic import SecretStr

    from tradeshock_agent_runtime import FallbackLLMProvider, build_llm_provider_from_settings
    from tradeshock_contracts.config import AppSettings

    cfg = AppSettings(
        _env_file=None,  # type: ignore[call-arg]
        openrouter_api_key=SecretStr("or-test-key"),
        model_name="liquid/lfm-3-1.7b:free",
        groq_api_key=SecretStr("groq-test-key"),
    )
    provider = build_llm_provider_from_settings(cfg)
    assert isinstance(provider, FallbackLLMProvider)
    assert cfg.llm_base_url == "https://openrouter.ai/api"
    assert cfg.groq_base_url == "https://api.groq.com/openai"
    assert cfg.groq_fallback_model == "qwen/qwen3.8-27b"
    assert cfg.groq_secondary_fallback_model == "openai/gpt-oss-120b"
