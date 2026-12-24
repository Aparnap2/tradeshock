"""v0.3 PostgreSQL 16 integration: real semantic embeddings, reindex, backs + checkpoint resume."""

from __future__ import annotations

import os
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text

from tradeshock_agent_runtime.embeddings import HashEmbeddingBackend
from tradeshock_api.main import create_app
from tradeshock_api.reindex_embeddings import reindex_database
from tradeshock_api.services_rag import ingest_document
from tradeshock_contracts.config import AppSettings, Environment
from tradeshock_database.models import TenantModel
from tradeshock_database.session import create_database_handle

PG_URL = os.getenv("TEST_POSTGRES_URL")
SEMANTIC_MODEL = "BAAI/bge-small-en-v1.5"

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not PG_URL, reason="TEST_POSTGRES_URL not set"),
]


def _pg_settings() -> AppSettings:
    assert PG_URL is not None
    return AppSettings(
        environment=Environment.TEST,
        database_url=PG_URL,
        embedding_backend="local",
        session_secret="pg-int-test-session-secret-at-least-32-chars-00",  # type: ignore[arg-type]
        argon2_time_cost=1,
        argon2_memory_cost_kib=8192,
        db_connect_timeout_seconds=5.0,
    )


async def _register(client: AsyncClient) -> tuple[dict[str, str], str]:
    stamp = str(uuid4())[:8]
    slug = f"pg-v03-{stamp}"
    res = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": f"PG Tenant {stamp}",
            "tenant_slug": slug,
            "email": f"pg-{stamp}@example.com",
            "display_name": "PG Owner",
            "password": "StrongPgPassword!123",
        },
    )
    assert res.status_code == 201, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}, slug


async def test_pgvector_semantic_embeddings_backfill_reindex_and_checkpoint_resume() -> None:
    cfg = _pg_settings()
    db = create_database_handle(cfg.async_database_url, connect_timeout_seconds=5.0)
    try:
        app = create_app(settings=cfg, db_handle=db)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            hdr, slug = await _register(client)
            async with db.session_factory() as session:
                tenant_id = (
                    await session.execute(select(TenantModel.id).where(TenantModel.slug == slug))
                ).scalar_one()

            assert (
                await client.post("/api/v1/imports/seed-intelligence-demo", headers=hdr)
            ).status_code == 201

            doc = await client.post(
                "/api/v1/documents",
                headers=hdr,
                json={
                    "title": "PG Vector Playbook",
                    "doc_type": "playbook",
                    "source_ref": f"playbook:pg-{uuid4()}",
                    "content": (
                        "Kaohsiung TWKHH closure playbook: reroute cargo via Taichung "
                        "and expedite critical SKUs by air freight."
                    ),
                    "is_synthetic": True,
                },
            )
            assert doc.status_code == 201, doc.text
            document_id = doc.json()["id"]
            assert doc.json()["embedding_model"] == SEMANTIC_MODEL

            # pgvector rows must actually exist in PostgreSQL with 384 dims and the semantic model.
            async with db.session_factory() as session:
                rows = (
                    await session.execute(
                        text(
                            "SELECT ce.model, vector_dims(ce.embedding) AS dims, "
                            "count(*) AS n "
                            "FROM evidence.chunk_embeddings ce "
                            "JOIN evidence.document_chunks dc ON dc.id = ce.chunk_id "
                            "WHERE dc.document_id = CAST(:doc_id AS uuid) "
                            "GROUP BY ce.model, dims"
                        ),
                        {"doc_id": document_id},
                    )
                ).all()
            assert rows, "no pgvector embedding rows persisted"
            assert all(r.dims == 384 for r in rows)
            assert all(r.model == SEMANTIC_MODEL for r in rows)
            assert sum(r.n for r in rows) >= 1

            # Tuned query with no lexical overlap retrieves the semantic document.
            semantic_doc = await client.post(
                "/api/v1/documents",
                headers=hdr,
                json={
                    "title": "Harbour Operations Note",
                    "doc_type": "report",
                    "source_ref": f"report:semantic-{uuid4()}",
                    "content": (
                        "Vessels wait offshore while terminal berths are congested and "
                        "container unloading slows at the harbour."
                    ),
                    "is_synthetic": True,
                },
            )
            assert semantic_doc.status_code == 201, semantic_doc.text
            semantic_id = semantic_doc.json()["id"]
            search = await client.post(
                "/api/v1/documents/search",
                headers=hdr,
                json={
                    "query": "shipping ports are jammed and cargo ships are stuck outside",
                    "top_k": 3,
                },
            )
            assert search.status_code == 200, search.text
            body = search.json()
            assert body["retrieval_mode"] == f"hybrid_lexical_plus_{SEMANTIC_MODEL}"
            matches = [r for r in body["results"] if r["document_id"] == semantic_id]
            assert matches, body
            assert matches[0]["lexical_score"] == 0.0
            assert matches[0]["vector_score"] >= 0.3

            # Legacy hash-model document is lazily re-embedded with the active model on search.
            async with db.session_factory() as session:
                legacy_doc, created = await ingest_document(
                    session,
                    tenant_id,
                    title="Legacy Hash Note",
                    doc_type="note",
                    source_ref=f"legacy:{uuid4()}",
                    content="Legacy note about harbour cranes and container berth queues.",
                    embedding_backend=HashEmbeddingBackend(),
                    is_synthetic=True,
                )
                await session.commit()
                legacy_id = str(legacy_doc.id)
                assert created is True

            backfill_search = await client.post(
                "/api/v1/documents/search",
                headers=hdr,
                json={"query": "container terminal crane queue", "top_k": 5},
            )
            assert backfill_search.status_code == 200, backfill_search.text
            async with db.session_factory() as session:
                legacy_models = (
                    (
                        await session.execute(
                            text(
                                "SELECT ce.model FROM evidence.chunk_embeddings ce "
                                "JOIN evidence.document_chunks dc ON dc.id = ce.chunk_id "
                                "WHERE dc.document_id = CAST(:doc_id AS uuid)"
                            ),
                            {"doc_id": legacy_id},
                        )
                    )
                    .scalars()
                    .all()
                )
                legacy_doc_model = (
                    await session.execute(
                        text("SELECT embedding_model FROM evidence.documents WHERE id = :id"),
                        {"id": legacy_id},
                    )
                ).scalar_one()
            assert legacy_models
            assert all(model == SEMANTIC_MODEL for model in legacy_models)
            assert legacy_doc_model == SEMANTIC_MODEL

            # Explicit reindex upgrades all tenant chunk vectors back to the active model.
            async with db.session_factory() as session:
                await session.execute(
                    text(
                        "UPDATE evidence.chunk_embeddings SET model = 'legacy-hash-v0' "
                        "WHERE tenant_id = :tid"
                    ),
                    {"tid": tenant_id},
                )
                await session.execute(
                    text(
                        "UPDATE evidence.documents SET embedding_model = 'legacy-hash-v0' "
                        "WHERE tenant_id = :tid"
                    ),
                    {"tid": tenant_id},
                )
                await session.commit()
            stats = await reindex_database(cfg, tenant_id=tenant_id)
            assert stats["embedding_model"] == SEMANTIC_MODEL
            tenants_stats = stats["tenants"]
            assert isinstance(tenants_stats, list) and tenants_stats
            entry = tenants_stats[0]
            assert isinstance(entry, dict)
            assert int(str(entry["chunks_reindexed"])) >= 2
            async with db.session_factory() as session:
                models = (
                    (
                        await session.execute(
                            text(
                                "SELECT DISTINCT model FROM evidence.chunk_embeddings "
                                "WHERE tenant_id = :tid"
                            ),
                            {"tid": tenant_id},
                        )
                    )
                    .scalars()
                    .all()
                )
                doc_models = (
                    (
                        await session.execute(
                            text(
                                "SELECT DISTINCT embedding_model FROM evidence.documents "
                                "WHERE tenant_id = :tid"
                            ),
                            {"tid": tenant_id},
                        )
                    )
                    .scalars()
                    .all()
                )
            assert models == [SEMANTIC_MODEL]
            assert doc_models == [SEMANTIC_MODEL]

            ev = await client.post(
                "/api/v1/events/ingest",
                headers=hdr,
                json={
                    "title": "Kaohsiung port shutdown disrupts TWKHH cargo",
                    "body": "Major berth closure in Taiwan blocks outbound shipments.",
                    "severity": "high",
                    "is_synthetic": True,
                },
            )
            assert ev.status_code == 201, ev.text

            inv = await client.post(
                "/api/v1/investigations",
                headers=hdr,
                json={"event_id": ev.json()["id"], "disruption_days": 30},
            )
            assert inv.status_code == 201, inv.text
            inv_body = inv.json()
            thread_id = inv_body["thread_id"]

            async with db.session_factory() as session:
                ckpt_count = (
                    await session.execute(
                        text(
                            "SELECT count(*) FROM investigations.langgraph_checkpoints "
                            "WHERE thread_id = :tid"
                        ),
                        {"tid": thread_id},
                    )
                ).scalar_one()
            assert ckpt_count >= 1

            reassessed = await client.post(
                f"/api/v1/investigations/{inv_body['id']}/reassess",
                headers=hdr,
                json={"reason": "pg_resume_proof"},
            )
            assert reassessed.status_code == 200, reassessed.text
            assert reassessed.json()["resumed_from_checkpoint"] is True
            assert reassessed.json()["stage"] == "completed"
    finally:
        await db.dispose()
