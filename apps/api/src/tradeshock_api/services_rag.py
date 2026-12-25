"""Tenant-scoped RAG document ingestion, deterministic chunks, and pgvector storage."""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import delete, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from tradeshock_agent_runtime.embeddings import EmbeddingBackend
from tradeshock_contracts.intelligence import (
    DocumentResponse,
    DocumentSearchResponse,
    RetrievedChunkResponse,
)
from tradeshock_database.lifecycle_models import DocumentChunkModel, DocumentModel
from tradeshock_domain.normalization import clean_external_text
from tradeshock_domain.rag import (
    RagChunk,
    RetrievedChunk,
    chunk_document,
    retrieve_chunks,
    sanitize_excerpt,
    to_pgvector_literal,
)


def _is_postgres(session: AsyncSession) -> bool:
    bind = session.get_bind()
    return bind is not None and bind.dialect.name == "postgresql"


def _parse_vector(raw: str) -> tuple[float, ...]:
    cleaned = raw.strip()
    if cleaned.startswith("[") and cleaned.endswith("]"):
        cleaned = cleaned[1:-1]
    if not cleaned:
        return ()
    return tuple(float(part) for part in cleaned.split(","))


def _to_document_response(doc: DocumentModel) -> DocumentResponse:
    return DocumentResponse(
        id=doc.id,
        title=doc.title,
        doc_type=doc.doc_type,
        source_ref=doc.source_ref,
        version=doc.version,
        chunk_count=doc.chunk_count,
        embedding_model=doc.embedding_model,
        metadata=dict(doc.doc_metadata),
        is_synthetic=doc.is_synthetic,
        created_at=doc.created_at,
    )


def document_to_response(doc: DocumentModel) -> DocumentResponse:
    return _to_document_response(doc)


async def list_documents(session: AsyncSession, tenant_id: UUID) -> list[DocumentModel]:
    rows = (
        (
            await session.execute(
                select(DocumentModel)
                .where(DocumentModel.tenant_id == tenant_id)
                .order_by(DocumentModel.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return list(rows)


async def _persist_embedding_rows(
    session: AsyncSession,
    *,
    tenant_id: UUID,
    chunk_ids: Sequence[UUID],
    vectors: Sequence[Sequence[float]],
    model_name: str,
) -> None:
    for chunk_id, vector in zip(chunk_ids, vectors, strict=True):
        await session.execute(
            text(
                "INSERT INTO evidence.chunk_embeddings (chunk_id, tenant_id, embedding, model) "
                "VALUES (:chunk_id, :tenant_id, CAST(:embedding AS vector), :model) "
                "ON CONFLICT (chunk_id) DO UPDATE SET "
                "embedding = EXCLUDED.embedding, model = EXCLUDED.model"
            ),
            {
                "chunk_id": chunk_id,
                "tenant_id": tenant_id,
                "embedding": to_pgvector_literal(vector),
                "model": model_name,
            },
        )


async def ingest_document(
    session: AsyncSession,
    tenant_id: UUID,
    *,
    title: str,
    doc_type: str,
    source_ref: str,
    content: str,
    embedding_backend: EmbeddingBackend,
    metadata: dict[str, Any] | None = None,
    is_synthetic: bool = False,
) -> tuple[DocumentModel, bool]:
    """Ingest a tenant document idempotently by content hash, storing chunks + embeddings."""
    cleaned_content = clean_external_text(content, max_length=200_000)
    if not cleaned_content:
        raise ValueError("Document content is empty after sanitization.")
    content_hash = hashlib.sha256(cleaned_content.encode("utf-8")).hexdigest()
    existing = (
        await session.execute(
            select(DocumentModel).where(
                DocumentModel.tenant_id == tenant_id,
                DocumentModel.content_hash == content_hash,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        return existing, False

    chunk_specs = chunk_document(cleaned_content)
    vectors = await embedding_backend.aembed_texts(
        [spec.content for spec in chunk_specs],
        correlation_id=f"document:{content_hash[:12]}",
    )
    if len(vectors) != len(chunk_specs):
        raise ValueError("Embedding backend returned an unexpected number of vectors.")

    doc = DocumentModel(
        id=uuid4(),
        tenant_id=tenant_id,
        title=clean_external_text(title, max_length=240),
        doc_type=doc_type.strip()[:40] or "internal",
        source_ref=source_ref.strip()[:300],
        content=cleaned_content,
        content_hash=content_hash,
        version=1,
        chunk_count=len(chunk_specs),
        embedding_model=embedding_backend.model_name,
        doc_metadata=dict(metadata or {}),
        is_synthetic=is_synthetic,
    )
    session.add(doc)
    await session.flush()

    use_pg = _is_postgres(session)
    for spec, vector in zip(chunk_specs, vectors, strict=True):
        chunk_id = uuid4()
        chunk = DocumentChunkModel(
            id=chunk_id,
            tenant_id=tenant_id,
            document_id=doc.id,
            chunk_index=spec.chunk_index,
            content=spec.content,
            token_count=spec.token_count,
            content_hash=spec.content_hash,
        )
        session.add(chunk)
        if use_pg:
            await session.flush()
            await _persist_embedding_rows(
                session,
                tenant_id=tenant_id,
                chunk_ids=[chunk_id],
                vectors=[vector],
                model_name=embedding_backend.model_name,
            )
    await session.flush()
    return doc, True


async def delete_document(session: AsyncSession, tenant_id: UUID, document_id: UUID) -> bool:
    doc = (
        await session.execute(
            select(DocumentModel).where(
                DocumentModel.id == document_id,
                DocumentModel.tenant_id == tenant_id,
            )
        )
    ).scalar_one_or_none()
    if doc is None:
        return False
    if _is_postgres(session):
        await session.execute(
            text(
                "DELETE FROM evidence.chunk_embeddings WHERE tenant_id = :tid "
                "AND chunk_id IN (SELECT id FROM evidence.document_chunks "
                "WHERE document_id = :doc_id AND tenant_id = :tid)"
            ),
            {"tid": tenant_id, "doc_id": document_id},
        )
    await session.execute(
        delete(DocumentChunkModel).where(
            DocumentChunkModel.tenant_id == tenant_id,
            DocumentChunkModel.document_id == document_id,
        )
    )
    await session.delete(doc)
    return True


async def _load_tenant_chunks(
    session: AsyncSession,
    tenant_id: UUID,
    embedding_backend: EmbeddingBackend,
) -> list[RagChunk]:
    docs = {
        d.id: d
        for d in (
            await session.execute(select(DocumentModel).where(DocumentModel.tenant_id == tenant_id))
        )
        .scalars()
        .all()
    }
    if not docs:
        return []
    chunks = (
        (
            await session.execute(
                select(DocumentChunkModel)
                .where(DocumentChunkModel.tenant_id == tenant_id)
                .order_by(DocumentChunkModel.document_id, DocumentChunkModel.chunk_index)
                .limit(2000)
            )
        )
        .scalars()
        .all()
    )
    if not chunks:
        return []

    use_pg = _is_postgres(session)
    embeddings: dict[str, tuple[float, ...]] = {}
    if use_pg:
        rows = (
            await session.execute(
                text(
                    "SELECT chunk_id::text AS chunk_id, embedding::text AS embedding, model "
                    "FROM evidence.chunk_embeddings WHERE tenant_id = :tid"
                ),
                {"tid": tenant_id},
            )
        ).all()
        stored: dict[str, tuple[str, tuple[float, ...]]] = {}
        for row in rows:
            stored[str(row.chunk_id)] = (str(row.model), _parse_vector(str(row.embedding)))

        stale_chunks: list[DocumentChunkModel] = []
        for chunk in chunks:
            entry = stored.get(str(chunk.id))
            if entry is None or entry[0] != embedding_backend.model_name:
                stale_chunks.append(chunk)
            else:
                embeddings[str(chunk.id)] = entry[1]

        if stale_chunks:
            vectors = await embedding_backend.aembed_texts(
                [chunk.content for chunk in stale_chunks],
                correlation_id=f"backfill:{tenant_id}",
            )
            await _persist_embedding_rows(
                session,
                tenant_id=tenant_id,
                chunk_ids=[chunk.id for chunk in stale_chunks],
                vectors=vectors,
                model_name=embedding_backend.model_name,
            )
            for chunk, vector in zip(stale_chunks, vectors, strict=True):
                embeddings[str(chunk.id)] = tuple(vector)
            affected_doc_ids = {chunk.document_id for chunk in stale_chunks}
            await session.execute(
                update(DocumentModel)
                .where(
                    DocumentModel.tenant_id == tenant_id,
                    DocumentModel.id.in_(affected_doc_ids),
                )
                .values(embedding_model=embedding_backend.model_name)
            )
            for doc_id in affected_doc_ids:
                doc = docs.get(doc_id)
                if doc is not None:
                    doc.embedding_model = embedding_backend.model_name
    else:
        vectors = await embedding_backend.aembed_texts(
            [chunk.content for chunk in chunks],
            correlation_id=f"load:{tenant_id}",
        )
        for chunk, vector in zip(chunks, vectors, strict=True):
            embeddings[str(chunk.id)] = tuple(vector)

    result: list[RagChunk] = []
    for chunk in chunks:
        doc = docs.get(chunk.document_id)
        if doc is None:
            continue
        result.append(
            RagChunk(
                chunk_id=str(chunk.id),
                document_id=str(doc.id),
                document_title=doc.title,
                source_ref=doc.source_ref,
                content=chunk.content,
                embedding=embeddings.get(str(chunk.id)),
                chunk_index=chunk.chunk_index,
            )
        )
    return result


async def _query_embedding(
    embedding_backend: EmbeddingBackend,
    query: str,
    *,
    correlation_id: str,
) -> tuple[float, ...] | None:
    if not query.strip():
        return None
    vectors = await embedding_backend.aembed_texts([query], correlation_id=correlation_id)
    if not vectors:
        return None
    return tuple(vectors[0])


async def search_documents(
    session: AsyncSession,
    tenant_id: UUID,
    *,
    query: str,
    embedding_backend: EmbeddingBackend,
    top_k: int = 5,
) -> DocumentSearchResponse:
    """Run bounded tenant-scoped hybrid retrieval over persisted chunks."""
    chunks = await _load_tenant_chunks(session, tenant_id, embedding_backend)
    query_vector = await _query_embedding(
        embedding_backend, query, correlation_id=f"search:{tenant_id}"
    )
    ranked = retrieve_chunks(query, chunks, top_k=top_k, query_embedding=query_vector)
    results: list[RetrievedChunkResponse] = []
    for item in ranked:
        results.append(
            RetrievedChunkResponse(
                chunk_id=UUID(item.chunk.chunk_id),
                document_id=UUID(item.chunk.document_id),
                document_title=item.chunk.document_title,
                source_ref=item.chunk.source_ref,
                chunk_index=item.chunk.chunk_index,
                excerpt=sanitize_excerpt(item.chunk.content, max_length=400),
                lexical_score=item.lexical_score,
                vector_score=item.vector_score,
                combined_score=item.combined_score,
            )
        )
    return DocumentSearchResponse(
        query=query,
        retrieval_mode=f"hybrid_lexical_plus_{embedding_backend.model_name}",
        results=results,
    )


async def retrieve_all_ranked(
    session: AsyncSession,
    tenant_id: UUID,
    *,
    query: str,
    embedding_backend: EmbeddingBackend,
    top_k: int = 3,
) -> list[RetrievedChunk]:
    chunks = await _load_tenant_chunks(session, tenant_id, embedding_backend)
    query_vector = await _query_embedding(
        embedding_backend, query, correlation_id=f"retrieve:{tenant_id}"
    )
    return retrieve_chunks(query, chunks, top_k=top_k, query_embedding=query_vector)


async def reindex_tenant_embeddings(
    session: AsyncSession,
    tenant_id: UUID,
    embedding_backend: EmbeddingBackend,
    *,
    batch_size: int = 64,
) -> dict[str, int]:
    """Re-embed every tenant chunk with ``embedding_backend`` (PostgreSQL pgvector store)."""
    if not _is_postgres(session):
        raise ValueError("Reindexing embeddings requires PostgreSQL with pgvector.")
    if batch_size < 1:
        raise ValueError("batch_size must be >= 1.")
    docs = (
        (await session.execute(select(DocumentModel).where(DocumentModel.tenant_id == tenant_id)))
        .scalars()
        .all()
    )
    chunks = (
        (
            await session.execute(
                select(DocumentChunkModel)
                .where(DocumentChunkModel.tenant_id == tenant_id)
                .order_by(DocumentChunkModel.document_id, DocumentChunkModel.chunk_index)
            )
        )
        .scalars()
        .all()
    )
    reindexed_chunks = 0
    for start in range(0, len(chunks), batch_size):
        batch = chunks[start : start + batch_size]
        vectors = await embedding_backend.aembed_texts(
            [chunk.content for chunk in batch],
            correlation_id=f"reindex:{tenant_id}",
        )
        await _persist_embedding_rows(
            session,
            tenant_id=tenant_id,
            chunk_ids=[chunk.id for chunk in batch],
            vectors=vectors,
            model_name=embedding_backend.model_name,
        )
        reindexed_chunks += len(batch)
    if docs:
        await session.execute(
            update(DocumentModel)
            .where(DocumentModel.tenant_id == tenant_id)
            .values(embedding_model=embedding_backend.model_name)
        )
    for doc in docs:
        doc.embedding_model = embedding_backend.model_name
    await session.flush()
    return {
        "documents_reindexed": len(docs),
        "chunks_reindexed": reindexed_chunks,
    }
