"""v0.2 PostgreSQL 16 integration: pgvector embeddings + durable checkpoint resume."""

from __future__ import annotations

import os
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from tradeshock_api.main import create_app
from tradeshock_contracts.config import AppSettings, Environment
from tradeshock_database.session import create_database_handle

PG_URL = os.getenv("TEST_POSTGRES_URL")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not PG_URL, reason="TEST_POSTGRES_URL not set"),
]


def _pg_settings() -> AppSettings:
    assert PG_URL is not None
    return AppSettings(
        environment=Environment.TEST,
        database_url=PG_URL,
        session_secret="pg-int-test-session-secret-at-least-32-chars-00",  # type: ignore[arg-type]
        argon2_time_cost=1,
        argon2_memory_cost_kib=8192,
        db_connect_timeout_seconds=5.0,
    )


async def _register(client: AsyncClient) -> dict[str, str]:
    stamp = str(uuid4())[:8]
    res = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": f"PG Tenant {stamp}",
            "tenant_slug": f"pg-v02-{stamp}",
            "email": f"pg-{stamp}@example.com",
            "display_name": "PG Owner",
            "password": "StrongPgPassword!123",
        },
    )
    assert res.status_code == 201, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


async def test_pgvector_embeddings_stored_and_checkpoint_resume() -> None:
    cfg = _pg_settings()
    db = create_database_handle(cfg.async_database_url, connect_timeout_seconds=5.0)
    try:
        app = create_app(settings=cfg, db_handle=db)
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            hdr = await _register(client)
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

            # pgvector rows must actually exist in PostgreSQL with 384 dims.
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
            assert all(r.model == "hash-bow-v1" for r in rows)
            assert sum(r.n for r in rows) >= 1

            search = await client.post(
                "/api/v1/documents/search",
                headers=hdr,
                json={"query": "Kaohsiung TWKHH reroute Taichung", "top_k": 3},
            )
            assert search.status_code == 200
            assert search.json()["results"]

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
