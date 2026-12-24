"""v0.3 semantic embedding backends, RAG model propagation, and reindex helpers."""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any
from uuid import uuid4

import httpx
import pytest
from pydantic import SecretStr, ValidationError
from tests.unit.db_helpers import make_sqlite_test_db

from tradeshock_agent_runtime.embeddings import (
    HashEmbeddingBackend,
    LocalFastEmbedBackend,
    ProviderEmbeddingBackend,
    build_embedding_backend,
)
from tradeshock_api.services_rag import (
    delete_document,
    document_to_response,
    ingest_document,
    list_documents,
    reindex_tenant_embeddings,
    retrieve_all_ranked,
    search_documents,
)
from tradeshock_contracts.config import AppSettings
from tradeshock_domain.errors import ExternalProviderError
from tradeshock_domain.rag import RagChunk, retrieve_chunks


class _FakeBackend:
    model_name = "fake-semantic-v1"
    dimensions = 384

    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    async def aembed_texts(
        self,
        texts: Sequence[str],
        *,
        correlation_id: str = "embed",
    ) -> list[list[float]]:
        self.calls.append(list(texts))
        return [[1.0] + [0.0] * 383 for _ in texts]


def _unit_vector(index: int = 0) -> list[float]:
    vec = [0.0] * 384
    vec[index] = 1.0
    return vec


async def test_hash_backend_and_query_embedding_override() -> None:
    backend = HashEmbeddingBackend()
    assert backend.model_name == "hash-bow-v1"
    assert backend.dimensions == 384
    assert await backend.aembed_texts([]) == []

    vectors = await backend.aembed_texts(["port closure", "port closure"])
    assert len(vectors) == 2
    assert len(vectors[0]) == 384
    assert vectors[0] == vectors[1]

    chunk_one = RagChunk(
        chunk_id="c1",
        document_id="d1",
        document_title="t",
        source_ref="r",
        content="alpha beta",
        embedding=tuple(_unit_vector(0)),
    )
    chunk_two = RagChunk(
        chunk_id="c2",
        document_id="d1",
        document_title="t",
        source_ref="r",
        content="alpha beta",
        embedding=tuple(_unit_vector(1)),
    )
    ranked = retrieve_chunks(
        "alpha beta",
        [chunk_one, chunk_two],
        top_k=2,
        query_embedding=tuple(_unit_vector(1)),
    )
    assert [r.chunk.chunk_id for r in ranked] == ["c2", "c1"]
    assert ranked[0].vector_score == 1.0
    assert ranked[1].vector_score == 0.0
    assert retrieve_chunks("anything", []) == []


async def test_local_backend_lazy_loads_once_and_validates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, str | None]] = []

    class FakeModel:
        def embed(self, texts: list[str]) -> list[list[float]]:
            return [[1.0] + [0.0] * 383 for _ in texts]

    def fake_loader(model_name: str, cache_dir: str | None) -> Any:
        calls.append((model_name, cache_dir))
        return FakeModel()

    monkeypatch.setattr("tradeshock_agent_runtime.embeddings._load_fastembed_model", fake_loader)
    backend = LocalFastEmbedBackend(model_name="test/model", cache_dir="cache-dir")
    assert backend.is_loaded is False
    assert await backend.aembed_texts([]) == []
    assert calls == []

    vectors = await backend.aembed_texts(["one", "two"])
    assert backend.is_loaded is True
    assert calls == [("test/model", "cache-dir")]
    assert len(vectors) == 2
    assert all(len(v) == 384 and v[0] == 1.0 for v in vectors)

    await backend.aembed_texts(["three"])
    assert len(calls) == 1


async def test_local_backend_wraps_load_inference_and_shape_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def failing_loader(_model_name: str, _cache_dir: str | None) -> Any:
        raise RuntimeError("missing model")

    monkeypatch.setattr("tradeshock_agent_runtime.embeddings._load_fastembed_model", failing_loader)
    with pytest.raises(ExternalProviderError, match="Failed to load"):
        await LocalFastEmbedBackend(model_name="bad/model").aembed_texts(["x"])

    class ShortModel:
        def embed(self, texts: list[str]) -> list[list[float]]:
            return [[0.1, 0.2, 0.3] for _ in texts]

    monkeypatch.setattr(
        "tradeshock_agent_runtime.embeddings._load_fastembed_model",
        lambda _name, _cache: ShortModel(),
    )
    with pytest.raises(ExternalProviderError, match="dimensions"):
        await LocalFastEmbedBackend(model_name="short/model").aembed_texts(["x"])

    class BrokenModel:
        def embed(self, texts: list[str]) -> list[list[float]]:
            raise RuntimeError("onnx failure")

    monkeypatch.setattr(
        "tradeshock_agent_runtime.embeddings._load_fastembed_model",
        lambda _name, _cache: BrokenModel(),
    )
    with pytest.raises(ExternalProviderError, match="inference failed"):
        await LocalFastEmbedBackend(model_name="broken/model").aembed_texts(["x"])

    class EmptyModel:
        def embed(self, texts: list[str]) -> list[list[float]]:
            return []

    monkeypatch.setattr(
        "tradeshock_agent_runtime.embeddings._load_fastembed_model",
        lambda _name, _cache: EmptyModel(),
    )
    with pytest.raises(ExternalProviderError, match="returned 0 vectors"):
        await LocalFastEmbedBackend(model_name="empty/model").aembed_texts(["x"])


async def test_provider_backend_posts_embeddings_and_validates() -> None:
    seen: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers.get("authorization")
        seen["payload"] = json.loads(request.content)
        return httpx.Response(200, json={"data": [{"embedding": _unit_vector(0)}]})

    settings = AppSettings(
        _env_file=None,  # type: ignore[call-arg]
        embedding_backend="provider",
        embedding_base_url="https://embed.example.test",
        embedding_model="text-embedding-test",
        embedding_api_key=SecretStr("test-key"),
    )
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        backend = build_embedding_backend(settings, client=client)
        assert isinstance(backend, ProviderEmbeddingBackend)
        assert backend.model_name == "text-embedding-test"
        assert await backend.aembed_texts([]) == []
        vectors = await backend.aembed_texts(["hello world"], correlation_id="corr-1")

    assert vectors == [_unit_vector(0)]
    assert seen["url"] == "https://embed.example.test/v1/embeddings"
    assert seen["auth"] == "Bearer test-key"
    assert seen["payload"] == {
        "model": "text-embedding-test",
        "input": ["hello world"],
    }


async def test_provider_backend_rejects_invalid_response_shapes() -> None:
    def wrong_dims(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": [{"embedding": [0.1, 0.2, 0.3]}]})

    settings = AppSettings(
        _env_file=None,  # type: ignore[call-arg]
        embedding_backend="provider",
        embedding_base_url="https://embed.example.test",
        embedding_model="text-embedding-test",
    )
    async with httpx.AsyncClient(transport=httpx.MockTransport(wrong_dims)) as client:
        backend = build_embedding_backend(settings, client=client)
        with pytest.raises(ExternalProviderError, match="dimensions"):
            await backend.aembed_texts(["hello"])

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _req: httpx.Response(500, json={}))
    ) as client:
        backend = build_embedding_backend(settings, client=client)
        with pytest.raises(ExternalProviderError, match="HTTP 500"):
            await backend.aembed_texts(["hello"])


def test_build_embedding_backend_defaults_and_validation() -> None:
    defaults = AppSettings(_env_file=None)  # type: ignore[call-arg]
    assert defaults.embedding_backend == "local"
    assert defaults.local_embedding_model == "BAAI/bge-small-en-v1.5"
    assert defaults.embedding_cache_dir is None
    local_backend = build_embedding_backend(defaults)
    assert isinstance(local_backend, LocalFastEmbedBackend)
    assert local_backend.model_name == "BAAI/bge-small-en-v1.5"
    assert local_backend.is_loaded is False

    normalized = AppSettings(
        _env_file=None,  # type: ignore[call-arg]
        embedding_backend="hash",
        local_embedding_model="  custom/model  ",
        embedding_cache_dir="  ",
    )
    assert normalized.local_embedding_model == "custom/model"
    assert normalized.embedding_cache_dir is None
    hash_backend = build_embedding_backend(normalized)
    assert isinstance(hash_backend, HashEmbeddingBackend)

    with pytest.raises(ValidationError):
        AppSettings(_env_file=None, local_embedding_model="   ")  # type: ignore[call-arg]
    with pytest.raises(ValidationError):
        AppSettings(
            _env_file=None,  # type: ignore[call-arg]
            embedding_backend="unknown",  # type: ignore[arg-type]
        )

    missing_provider = AppSettings(
        _env_file=None,  # type: ignore[call-arg]
        embedding_backend="provider",
    )
    with pytest.raises(ValueError, match="requires EMBEDDING_BASE_URL"):
        build_embedding_backend(missing_provider)


async def test_rag_service_propagates_backend_model_on_sqlite() -> None:
    db = await make_sqlite_test_db()
    try:
        tenant_id = uuid4()
        backend = _FakeBackend()
        async with db.session_factory() as session:
            doc, created = await ingest_document(
                session,
                tenant_id,
                title="Harbour Playbook",
                doc_type="playbook",
                source_ref="playbook:harbour",
                content="Harbour terminal congestion delays vessels and container unloading.",
                embedding_backend=backend,
            )
            await session.commit()
            assert created is True
            assert doc.embedding_model == "fake-semantic-v1"

            docs = await list_documents(session, tenant_id)
            assert len(docs) == 1
            assert document_to_response(docs[0]).embedding_model == "fake-semantic-v1"

            search = await search_documents(
                session,
                tenant_id,
                query="port backlog",
                embedding_backend=backend,
                top_k=3,
            )
            assert search.retrieval_mode == "hybrid_lexical_plus_fake-semantic-v1"
            assert len(search.results) == 1
            assert search.results[0].vector_score == 1.0
            assert search.results[0].lexical_score == 0.0

            ranked = await retrieve_all_ranked(
                session,
                tenant_id,
                query="port backlog",
                embedding_backend=backend,
            )
            assert len(ranked) == 1
            assert ranked[0].vector_score == 1.0

            with pytest.raises(ValueError, match="empty after sanitization"):
                await ingest_document(
                    session,
                    tenant_id,
                    title="Blank",
                    doc_type="note",
                    source_ref="blank",
                    content="   ",
                    embedding_backend=backend,
                )

            with pytest.raises(ValueError, match="requires PostgreSQL"):
                await reindex_tenant_embeddings(session, tenant_id, backend)

            assert await delete_document(session, tenant_id, doc.id) is True
            assert await delete_document(session, tenant_id, doc.id) is False
    finally:
        await db.dispose()


def test_reindex_cli_emits_json(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from tradeshock_api import reindex_embeddings as module

    captured: dict[str, Any] = {}

    async def fake_reindex(
        settings: AppSettings,
        *,
        tenant_id: Any = None,
        batch_size: int = 64,
    ) -> dict[str, object]:
        captured["tenant_id"] = tenant_id
        captured["batch_size"] = batch_size
        return {
            "embedding_backend": settings.embedding_backend,
            "embedding_model": "fake-model",
            "tenants": [],
        }

    monkeypatch.setattr(module, "reindex_database", fake_reindex)
    cfg = AppSettings(_env_file=None, embedding_backend="hash")  # type: ignore[call-arg]
    monkeypatch.setattr(module, "load_settings", lambda: cfg)
    tenant_id = uuid4()
    module.main(["--tenant-id", str(tenant_id), "--batch-size", "7"])
    payload = json.loads(capsys.readouterr().out)
    assert captured == {"tenant_id": tenant_id, "batch_size": 7}
    assert payload["embedding_backend"] == "hash"
    assert payload["embedding_model"] == "fake-model"
