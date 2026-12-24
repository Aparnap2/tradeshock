"""Semantic embedding backends for tenant document retrieval.

Three interchangeable backends implement the same protocol:

- ``hash``: deterministic signed hashing bag-of-words (384-dim) for offline tests.
  Explicitly labelled ``hash-bow-v1`` and never presented as semantic ML.
- ``local``: local ONNX semantic model (``BAAI/bge-small-en-v1.5``) via fastembed,
  lazily loaded on first use and run off the event loop.
- ``provider``: OpenAI-compatible ``/v1/embeddings`` endpoint when explicitly configured.
"""

from __future__ import annotations

import asyncio
import threading
from collections.abc import Sequence
from typing import Any, Protocol

import httpx

from tradeshock_agent_runtime.providers import (
    OpenAICompatibleEmbeddingProvider,
    ProviderConfig,
)
from tradeshock_contracts.config import AppSettings
from tradeshock_domain.errors import ExternalProviderError
from tradeshock_domain.rag import (
    EMBEDDING_DIM,
    EMBEDDING_MODEL_NAME,
    SEMANTIC_EMBEDDING_MODEL_NAME,
    hash_embedding,
)


class EmbeddingBackend(Protocol):
    """Async text embedding interface shared by hash, local, and provider backends."""

    model_name: str
    dimensions: int

    async def aembed_texts(
        self,
        texts: Sequence[str],
        *,
        correlation_id: str = "embed",
    ) -> list[list[float]]:
        """Return one vector per input text using this backend's model."""
        ...


def _validate_vectors(
    vectors: list[list[float]],
    *,
    expected: int,
    dimensions: int,
    model_name: str,
) -> list[list[float]]:
    if len(vectors) != expected:
        raise ExternalProviderError(
            f"Embedding backend '{model_name}' returned {len(vectors)} vectors "
            f"for {expected} texts."
        )
    for vector in vectors:
        if len(vector) != dimensions:
            raise ExternalProviderError(
                f"Embedding backend '{model_name}' returned {len(vector)} dimensions "
                f"(expected {dimensions})."
            )
    return vectors


class HashEmbeddingBackend:
    """Deterministic offline hashing backend (NOT a semantic model)."""

    model_name = EMBEDDING_MODEL_NAME
    dimensions = EMBEDDING_DIM

    async def aembed_texts(
        self,
        texts: Sequence[str],
        *,
        correlation_id: str = "embed",  # noqa: ARG002
    ) -> list[list[float]]:
        return [hash_embedding(text) for text in texts]


def _load_fastembed_model(model_name: str, cache_dir: str | None) -> Any:
    from fastembed import TextEmbedding

    kwargs: dict[str, Any] = {"model_name": model_name}
    if cache_dir:
        kwargs["cache_dir"] = cache_dir
    return TextEmbedding(**kwargs)


class LocalFastEmbedBackend:
    """Local ONNX semantic embedding backend (``BAAI/bge-small-en-v1.5`` by default)."""

    dimensions = EMBEDDING_DIM

    def __init__(
        self,
        *,
        model_name: str = SEMANTIC_EMBEDDING_MODEL_NAME,
        cache_dir: str | None = None,
    ) -> None:
        self.model_name = model_name
        self.cache_dir = cache_dir
        self._model: Any | None = None
        self._lock = threading.Lock()

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    def _ensure_model(self) -> Any:
        model = self._model
        if model is not None:
            return model
        with self._lock:
            if self._model is None:
                try:
                    self._model = _load_fastembed_model(self.model_name, self.cache_dir)
                except Exception as exc:
                    raise ExternalProviderError(
                        f"Failed to load local embedding model '{self.model_name}'."
                    ) from exc
            return self._model

    def embed_texts_sync(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        model = self._ensure_model()
        try:
            raw = list(model.embed(list(texts)))
        except Exception as exc:
            raise ExternalProviderError(
                f"Local embedding inference failed for model '{self.model_name}'."
            ) from exc
        vectors = [[float(value) for value in vector] for vector in raw]
        return _validate_vectors(
            vectors,
            expected=len(texts),
            dimensions=self.dimensions,
            model_name=self.model_name,
        )

    async def aembed_texts(
        self,
        texts: Sequence[str],
        *,
        correlation_id: str = "embed",  # noqa: ARG002
    ) -> list[list[float]]:
        return await asyncio.to_thread(self.embed_texts_sync, list(texts))


class ProviderEmbeddingBackend:
    """OpenAI-compatible hosted embedding backend."""

    def __init__(
        self,
        provider: OpenAICompatibleEmbeddingProvider,
        *,
        model_name: str,
        dimensions: int = EMBEDDING_DIM,
    ) -> None:
        self._provider = provider
        self.model_name = model_name
        self.dimensions = dimensions

    async def aembed_texts(
        self,
        texts: Sequence[str],
        *,
        correlation_id: str = "embed",
    ) -> list[list[float]]:
        if not texts:
            return []
        vectors = await self._provider.embed(texts=list(texts), correlation_id=correlation_id)
        return _validate_vectors(
            vectors,
            expected=len(texts),
            dimensions=self.dimensions,
            model_name=self.model_name,
        )


def build_embedding_backend(
    settings: AppSettings,
    *,
    client: httpx.AsyncClient | None = None,
) -> EmbeddingBackend:
    """Resolve the configured embedding backend; local model loads lazily on first use."""
    backend = settings.embedding_backend
    if backend == "hash":
        return HashEmbeddingBackend()
    if backend == "local":
        return LocalFastEmbedBackend(
            model_name=settings.local_embedding_model,
            cache_dir=settings.embedding_cache_dir,
        )
    if backend == "provider":
        if not settings.embedding_base_url or not settings.embedding_model:
            raise ValueError(
                "EMBEDDING_BACKEND=provider requires EMBEDDING_BASE_URL and EMBEDDING_MODEL."
            )
        api_key = (
            settings.embedding_api_key.get_secret_value()
            if settings.embedding_api_key is not None
            else None
        )
        provider = OpenAICompatibleEmbeddingProvider(
            ProviderConfig(
                base_url=settings.embedding_base_url,
                model=settings.embedding_model,
                api_key=api_key,
                provider_name="embedding-provider",
                timeout_seconds=settings.external_http_timeout_seconds,
                max_retries=settings.llm_max_retries,
            ),
            client=client,
        )
        return ProviderEmbeddingBackend(provider, model_name=settings.embedding_model)
    raise ValueError(f"Unsupported embedding backend: {backend}")
