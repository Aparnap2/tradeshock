"""Tenant-scoped RAG document ingestion, deterministic chunks, and pgvector storage."""

from __future__ import annotations

import hashlib
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from tradeshock_contracts.intelligence import (
    DocumentResponse,
    DocumentSearchResponse,
    RetrievedChunkResponse,
)
from tradeshock_database.lifecycle_models import DocumentChunkModel, DocumentModel
from tradeshock_domain.normalization import clean_external_text
from tradeshock_domain.rag import (
    EMBEDDING_MODEL_NAME,
    RagChunk,
    RetrievedChunk,
    chunk_document,
    hash_embedding,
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
        embedding_model=EMBEDDING_MODEL_NAME,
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


async def ingest_document(
    session: AsyncSession,
    tenant_id: UUID,
    *,
    title: str,
    doc_type: str,
    source_ref: str,
    content: str,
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
        doc_metadata=dict(metadata or {}),
        is_synthetic=is_synthetic,
    )
    session.add(doc)
    await session.flush()

    use_pg = _is_postgres(session)
    for spec in chunk_specs:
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
            vector_literal = to_pgvector_literal(hash_embedding(spec.content))
            await session.execute(
                text(
                    "INSERT INTO evidence.chunk_embeddings (chunk_id, tenant_id, embedding, model) "
                    "VALUES (:chunk_id, :tenant_id, CAST(:embedding AS vector), :model) "
                    "ON CONFLICT (chunk_id) DO NOTHING"
                ),
                {
                    "chunk_id": chunk_id,
                    "tenant_id": tenant_id,
                    "embedding": vector_literal,
                    "model": EMBEDDING_MODEL_NAME,
                },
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


async def _load_tenant_chunks(session: AsyncSession, tenant_id: UUID) -> list[RagChunk]:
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
    embeddings: dict[str, tuple[float, ...]] = {}
    if _is_postgres(session):
        rows = (
            await session.execute(
                text(
                    "SELECT chunk_id::text AS chunk_id, embedding::text AS embedding "
                    "FROM evidence.chunk_embeddings WHERE tenant_id = :tid"
                ),
                {"tid": tenant_id},
            )
        ).all()
        for row in rows:
            embeddings[str(row.chunk_id)] = _parse_vector(str(row.embedding))

    result: list[RagChunk] = []
    for chunk in chunks:
        doc = docs.get(chunk.document_id)
        if doc is None:
            continue
        emb = embeddings.get(str(chunk.id))
        if emb is None and not _is_postgres(session):
            emb = tuple(hash_embedding(chunk.content))
        result.append(
            RagChunk(
                chunk_id=str(chunk.id),
                document_id=str(doc.id),
                document_title=doc.title,
                source_ref=doc.source_ref,
                content=chunk.content,
                embedding=emb,
                chunk_index=chunk.chunk_index,
            )
        )
    return result


async def search_documents(
    session: AsyncSession,
    tenant_id: UUID,
    *,
    query: str,
    top_k: int = 5,
) -> DocumentSearchResponse:
    """Run bounded tenant-scoped hybrid retrieval over persisted chunks."""
    chunks = await _load_tenant_chunks(session, tenant_id)
    ranked = retrieve_chunks(query, chunks, top_k=top_k)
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
        retrieval_mode=f"hybrid_lexical_plus_{EMBEDDING_MODEL_NAME}",
        results=results,
    )


async def retrieve_all_ranked(
    session: AsyncSession,
    tenant_id: UUID,
    *,
    query: str,
    top_k: int = 3,
) -> list[RetrievedChunk]:
    chunks = await _load_tenant_chunks(session, tenant_id)
    return retrieve_chunks(query, chunks, top_k=top_k)
