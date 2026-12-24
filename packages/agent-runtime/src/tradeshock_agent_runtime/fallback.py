"""Fallback LLM provider chain (e.g. OpenRouter primary -> Groq free-tier fallback)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TypeVar
from uuid import UUID

from pydantic import BaseModel

from tradeshock_agent_runtime.providers import (
    LLMCompletionResult,
    LLMProvider,
    OpenAICompatibleLLMProvider,
    ProviderConfig,
    UsageSink,
)
from tradeshock_contracts.config import AppSettings
from tradeshock_domain.errors import ExternalProviderError

TModel = TypeVar("TModel", bound=BaseModel)


class FallbackLLMProvider:
    """Try configured LLM providers in order, falling back on ``ExternalProviderError``.

    ``BudgetExceededError`` is deliberately NOT caught so callers enforce token budgets
    strictly across the chain.
    """

    def __init__(self, providers: Sequence[LLMProvider]) -> None:
        if not providers:
            raise ValueError("FallbackLLMProvider requires at least one provider.")
        self._providers = tuple(providers)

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
        """Execute providers sequentially until one returns validated structured output."""
        last_error: ExternalProviderError | None = None
        for provider in self._providers:
            try:
                return await provider.complete_structured(
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    response_model=response_model,
                    correlation_id=correlation_id,
                    tenant_id=tenant_id,
                    token_budget=token_budget,
                )
            except ExternalProviderError as exc:
                last_error = exc
        raise last_error or ExternalProviderError("All LLM providers in fallback chain failed.")


def build_llm_provider_from_settings(
    settings: AppSettings,
    *,
    usage_sink: UsageSink | None = None,
) -> LLMProvider | None:
    """Build primary + Groq fallback chain from ``AppSettings``, or ``None`` if unconfigured."""
    chain: list[LLMProvider] = []

    if settings.llm_base_url and settings.llm_model:
        primary_name = "openrouter" if "openrouter.ai" in settings.llm_base_url else "primary"
        chain.append(
            OpenAICompatibleLLMProvider(
                ProviderConfig(
                    base_url=settings.llm_base_url,
                    model=settings.llm_model,
                    api_key=(
                        settings.llm_api_key.get_secret_value()
                        if settings.llm_api_key is not None
                        else None
                    ),
                    provider_name=primary_name,
                    timeout_seconds=settings.llm_timeout_seconds,
                    max_retries=settings.llm_max_retries,
                    max_tokens=settings.llm_max_tokens,
                ),
                usage_sink=usage_sink,
            )
        )

    if settings.groq_api_key is not None:
        groq_key = settings.groq_api_key.get_secret_value()
        if settings.groq_fallback_model:
            chain.append(
                OpenAICompatibleLLMProvider(
                    ProviderConfig(
                        base_url=settings.groq_base_url,
                        model=settings.groq_fallback_model,
                        api_key=groq_key,
                        provider_name="groq",
                        timeout_seconds=settings.llm_timeout_seconds,
                        max_retries=settings.llm_max_retries,
                        max_tokens=settings.llm_max_tokens,
                        use_max_completion_tokens=True,
                        reasoning_effort=(
                            "low" if "gpt-oss" in settings.groq_fallback_model else None
                        ),
                    ),
                    usage_sink=usage_sink,
                )
            )
        if (
            settings.groq_secondary_fallback_model
            and settings.groq_secondary_fallback_model != settings.groq_fallback_model
        ):
            chain.append(
                OpenAICompatibleLLMProvider(
                    ProviderConfig(
                        base_url=settings.groq_base_url,
                        model=settings.groq_secondary_fallback_model,
                        api_key=groq_key,
                        provider_name="groq",
                        timeout_seconds=settings.llm_timeout_seconds,
                        max_retries=settings.llm_max_retries,
                        max_tokens=settings.llm_max_tokens,
                        use_max_completion_tokens=True,
                        reasoning_effort=(
                            "low" if "gpt-oss" in settings.groq_secondary_fallback_model else None
                        ),
                    ),
                    usage_sink=usage_sink,
                )
            )

    if not chain:
        return None
    if len(chain) == 1:
        return chain[0]
    return FallbackLLMProvider(chain)
