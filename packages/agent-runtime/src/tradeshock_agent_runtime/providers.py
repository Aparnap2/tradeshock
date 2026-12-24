"""Provider-agnostic OpenAI-compatible LLM and embedding adapters."""

from __future__ import annotations

import json
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol, TypeVar
from uuid import UUID

import httpx
from pydantic import BaseModel, ValidationError
from tenacity import AsyncRetrying, retry_if_exception_type, stop_after_attempt, wait_exponential

from tradeshock_contracts.api import UsageRecordInput
from tradeshock_domain.errors import BudgetExceededError, ExternalProviderError

TModel = TypeVar("TModel", bound=BaseModel)

UsageSink = Callable[[UsageRecordInput], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class ProviderConfig:
    """Runtime configuration for an OpenAI-compatible HTTP endpoint."""

    base_url: str
    model: str
    api_key: str | None = None
    provider_name: str = "openai-compatible"
    timeout_seconds: float = 15.0
    max_retries: int = 2
    max_tokens: int = 1024
    input_cost_per_1k_usd: Decimal = Decimal("0")
    output_cost_per_1k_usd: Decimal = Decimal("0")
    reasoning_effort: str | None = None
    use_max_completion_tokens: bool = False


@dataclass(frozen=True, slots=True)
class LLMCompletionResult[TModel: BaseModel]:
    """Validated structured output paired with token and cost metadata."""

    data: TModel
    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    estimated_cost_usd: Decimal
    latency_ms: int


class LLMProvider(Protocol):
    """Protocol for structured-output LLM providers."""

    async def complete_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[TModel],
        correlation_id: str,
        tenant_id: UUID | None = None,
        token_budget: int | None = None,
    ) -> LLMCompletionResult[TModel]:
        """Invoke the LLM and validate output against ``response_model``."""
        ...


class EmbeddingProvider(Protocol):
    """Protocol for text embedding providers."""

    async def embed(
        self,
        *,
        texts: list[str],
        correlation_id: str,
        tenant_id: UUID | None = None,
    ) -> list[list[float]]:
        """Return embedding vectors for ``texts``."""
        ...


class _RetryableHttpError(Exception):
    """Internal marker for transient HTTP failures eligible for retry."""


def _estimate_tokens(text: str) -> int:
    """Conservative token estimate (upper bound) for pre-dispatch budget checks.

    Uses at most 3 characters per token so the estimate never undercounts
    relative to common tokenizers; the provider's reported usage is enforced
    exactly against the budget after the call.
    """
    return max(1, len(text) // 3 + 1)


def _compute_cost(cfg: ProviderConfig, input_tokens: int, output_tokens: int) -> Decimal:
    in_cost = (Decimal(input_tokens) / Decimal(1000)) * cfg.input_cost_per_1k_usd
    out_cost = (Decimal(output_tokens) / Decimal(1000)) * cfg.output_cost_per_1k_usd
    return (in_cost + out_cost).quantize(Decimal("0.00000001"))


class OpenAICompatibleLLMProvider:
    """OpenAI-compatible chat-completions adapter (supports Ollama, hosted APIs, Mockoon)."""

    def __init__(
        self,
        config: ProviderConfig,
        *,
        usage_sink: UsageSink | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._config = config
        self._usage_sink = usage_sink
        self._external_client = client

    async def complete_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[TModel],
        correlation_id: str,
        tenant_id: UUID | None = None,
        token_budget: int | None = None,
    ) -> LLMCompletionResult[TModel]:
        """Call ``/v1/chat/completions`` with timeout, retries, budget, and Pydantic validation."""
        budget = token_budget if token_budget is not None else self._config.max_tokens
        estimated_input = _estimate_tokens(system_prompt) + _estimate_tokens(user_prompt)
        if estimated_input > budget:
            await self._emit_usage(
                UsageRecordInput(
                    tenant_id=tenant_id,
                    correlation_id=correlation_id,
                    provider=self._config.provider_name,
                    model=self._config.model,
                    operation="chat_completion",
                    input_tokens=estimated_input,
                    output_tokens=0,
                    estimated_cost_usd=Decimal("0"),
                    latency_ms=0,
                    status="budget_exceeded",
                )
            )
            raise BudgetExceededError(
                f"Estimated prompt tokens ({estimated_input}) exceed budget ({budget})."
            )

        url = f"{self._config.base_url.rstrip('/')}/v1/chat/completions"
        headers = {"Content-Type": "application/json", "X-Correlation-ID": correlation_id}
        if self._config.api_key:
            headers["Authorization"] = f"Bearer {self._config.api_key}"

        payload: dict[str, object] = {
            "model": self._config.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0,
            "response_format": {"type": "json_object"},
        }
        token_limit = min(self._config.max_tokens, budget)
        if self._config.use_max_completion_tokens:
            payload["max_completion_tokens"] = token_limit
        else:
            payload["max_tokens"] = token_limit
        if self._config.reasoning_effort is not None:
            payload["reasoning_effort"] = self._config.reasoning_effort

        start = time.perf_counter()
        try:
            body = await self._post_with_retry(url=url, headers=headers, payload=payload)
        except Exception as exc:
            latency_ms = int((time.perf_counter() - start) * 1000)
            await self._emit_usage(
                UsageRecordInput(
                    tenant_id=tenant_id,
                    correlation_id=correlation_id,
                    provider=self._config.provider_name,
                    model=self._config.model,
                    operation="chat_completion",
                    input_tokens=estimated_input,
                    output_tokens=0,
                    estimated_cost_usd=Decimal("0"),
                    latency_ms=latency_ms,
                    status="failed",
                )
            )
            if isinstance(exc, ExternalProviderError):
                raise
            raise ExternalProviderError(
                f"LLM provider '{self._config.provider_name}' request failed."
            ) from exc

        latency_ms = int((time.perf_counter() - start) * 1000)
        parsed, input_tokens, output_tokens = self._parse_response(body, response_model)
        total_tokens = input_tokens + output_tokens
        if total_tokens > budget:
            await self._emit_usage(
                UsageRecordInput(
                    tenant_id=tenant_id,
                    correlation_id=correlation_id,
                    provider=self._config.provider_name,
                    model=self._config.model,
                    operation="chat_completion",
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    estimated_cost_usd=Decimal("0"),
                    latency_ms=latency_ms,
                    status="budget_exceeded",
                )
            )
            raise BudgetExceededError(
                f"Provider-reported tokens ({total_tokens}) exceed budget ({budget})."
            )
        cost = _compute_cost(self._config, input_tokens, output_tokens)

        await self._emit_usage(
            UsageRecordInput(
                tenant_id=tenant_id,
                correlation_id=correlation_id,
                provider=self._config.provider_name,
                model=self._config.model,
                operation="chat_completion",
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                estimated_cost_usd=cost,
                latency_ms=latency_ms,
                status="succeeded",
            )
        )
        return LLMCompletionResult(
            data=parsed,
            provider=self._config.provider_name,
            model=self._config.model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            estimated_cost_usd=cost,
            latency_ms=latency_ms,
        )

    async def _post_with_retry(
        self,
        *,
        url: str,
        headers: dict[str, str],
        payload: dict[str, object],
    ) -> dict[str, object]:
        attempts = self._config.max_retries + 1
        async for attempt in AsyncRetrying(
            stop=stop_after_attempt(attempts),
            wait=wait_exponential(multiplier=0.05, min=0.05, max=1.0),
            retry=retry_if_exception_type(_RetryableHttpError),
            reraise=True,
        ):
            with attempt:
                try:
                    response = await self._send(url=url, headers=headers, payload=payload)
                except (httpx.TimeoutException, httpx.ConnectError, httpx.ReadError) as exc:
                    raise _RetryableHttpError("transient_network_error") from exc

                if response.status_code in {429, 500, 502, 503, 504}:
                    raise _RetryableHttpError(f"http_{response.status_code}")
                if response.status_code >= 400:
                    raise ExternalProviderError(
                        f"LLM provider returned HTTP {response.status_code}."
                    )
                try:
                    data = response.json()
                except ValueError as exc:
                    raise ExternalProviderError("LLM provider returned non-JSON response.") from exc
                if not isinstance(data, dict):
                    raise ExternalProviderError("LLM provider JSON root must be an object.")
                return data
        raise ExternalProviderError("LLM provider exhausted retry attempts.")

    async def _send(
        self,
        *,
        url: str,
        headers: dict[str, str],
        payload: dict[str, object],
    ) -> httpx.Response:
        if self._external_client is not None:
            return await self._external_client.post(
                url,
                headers=headers,
                json=payload,
                timeout=self._config.timeout_seconds,
            )
        async with httpx.AsyncClient(timeout=self._config.timeout_seconds) as client:
            return await client.post(url, headers=headers, json=payload)

    def _parse_response(
        self,
        body: dict[str, object],
        response_model: type[TModel],
    ) -> tuple[TModel, int, int]:
        choices = body.get("choices")
        if not isinstance(choices, list) or not choices:
            raise ExternalProviderError("LLM response missing non-empty 'choices'.")
        first = choices[0]
        if not isinstance(first, dict):
            raise ExternalProviderError("LLM choice entry must be an object.")
        message = first.get("message")
        if not isinstance(message, dict) or not isinstance(message.get("content"), str):
            raise ExternalProviderError("LLM choice missing string message content.")
        raw_content = message["content"]

        try:
            decoded = json.loads(raw_content)
            validated = response_model.model_validate(decoded)
        except (ValueError, ValidationError) as exc:
            raise ExternalProviderError("LLM structured output failed schema validation.") from exc

        usage = body.get("usage")
        if isinstance(usage, dict):
            in_tokens = usage.get("prompt_tokens")
            out_tokens = usage.get("completion_tokens")
            input_tokens = in_tokens if isinstance(in_tokens, int) and in_tokens >= 0 else 0
            output_tokens = out_tokens if isinstance(out_tokens, int) and out_tokens >= 0 else 0
        else:
            input_tokens = 0
            output_tokens = _estimate_tokens(raw_content)
        return validated, input_tokens, output_tokens

    async def _emit_usage(self, item: UsageRecordInput) -> None:
        if self._usage_sink is not None:
            await self._usage_sink(item)


class OpenAICompatibleEmbeddingProvider:
    """OpenAI-compatible ``/v1/embeddings`` adapter."""

    def __init__(
        self,
        config: ProviderConfig,
        *,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._config = config
        self._external_client = client

    async def embed(
        self,
        *,
        texts: list[str],
        correlation_id: str,
        tenant_id: UUID | None = None,  # noqa: ARG002
    ) -> list[list[float]]:
        """Generate embedding vectors with bounded timeout and strict response checks."""
        if not texts:
            return []
        url = f"{self._config.base_url.rstrip('/')}/v1/embeddings"
        headers = {"Content-Type": "application/json", "X-Correlation-ID": correlation_id}
        if self._config.api_key:
            headers["Authorization"] = f"Bearer {self._config.api_key}"
        payload = {"model": self._config.model, "input": texts}

        try:
            if self._external_client is not None:
                resp = await self._external_client.post(
                    url, headers=headers, json=payload, timeout=self._config.timeout_seconds
                )
            else:
                async with httpx.AsyncClient(timeout=self._config.timeout_seconds) as client:
                    resp = await client.post(url, headers=headers, json=payload)
        except httpx.HTTPError as exc:
            raise ExternalProviderError("Embedding provider request failed.") from exc

        if resp.status_code >= 400:
            raise ExternalProviderError(f"Embedding provider returned HTTP {resp.status_code}.")

        data = resp.json()
        entries = data.get("data") if isinstance(data, dict) else None
        if not isinstance(entries, list):
            raise ExternalProviderError("Embedding response missing 'data' list.")
        vectors: list[list[float]] = []
        for entry in entries:
            vec = entry.get("embedding") if isinstance(entry, dict) else None
            if not isinstance(vec, list) or not all(isinstance(v, (int, float)) for v in vec):
                raise ExternalProviderError("Embedding entry contains invalid vector values.")
            vectors.append([float(v) for v in vec])
        return vectors
