"""v0.2 tests: normalization/connectors, context/RAG, monitoring, ML, reports, reassess."""

from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import httpx
import pytest
from httpx import ASGITransport, AsyncClient
from tests.unit.db_helpers import make_sqlite_test_db

from tradeshock_api.connectors import ConnectorFetchError, fetch_url_text
from tradeshock_api.main import create_app
from tradeshock_contracts.config import AppSettings, Environment
from tradeshock_domain.connectors import (
    generate_synthetic_events,
    parse_gdelt_articles,
    parse_json_events,
    parse_rss_feed,
)
from tradeshock_domain.errors import AuthorizationError
from tradeshock_domain.monitoring import (
    MonitoringContext,
    MonitorRuleSpec,
    evaluate_rule,
    should_suppress,
    suppression_key,
)
from tradeshock_domain.normalization import (
    RelatedEventCandidate,
    coerce_reliability,
    detect_language,
    find_related_events,
    normalize_event,
    normalize_severity,
)
from tradeshock_domain.rag import (
    RagChunk,
    chunk_document,
    cosine_similarity,
    hash_embedding,
    retrieve_chunks,
    sanitize_excerpt,
)
from tradeshock_domain.reports import REPORT_CATALOG, neutralize_csv_cell, render_csv

_make_db = make_sqlite_test_db


def _cfg() -> AppSettings:
    return AppSettings(
        environment=Environment.TEST,
        database_url="sqlite+aiosqlite:///:memory:",
        embedding_backend="hash",
        session_secret="test-secret-value-at-least-32-characters-long",  # type: ignore[arg-type]
        argon2_time_cost=1,
        argon2_memory_cost_kib=8192,
    )


async def _register(client: AsyncClient, slug: str, email: str) -> dict[str, str]:
    res = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": f"Tenant {slug}",
            "tenant_slug": slug,
            "email": email,
            "display_name": "Ops Lead",
            "password": "StrongPassword!123",
        },
    )
    assert res.status_code == 201, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


# --- Domain: normalization & related events ---


def test_normalize_event_strips_html_and_coerces_fields() -> None:
    ev = normalize_event(
        "  Kaohsiung   port shutdown ",
        "<p>Berth closure at TWKHH in Taiwan.</p>\u200b",
        category="bogus",
        severity="SEVERE",
        source_reliability=Decimal("1.7"),
        adapter="rss",
    )
    assert ev.normalized_title == "Kaohsiung port shutdown"
    assert "<p>" not in ev.normalized_body
    assert "\u200b" not in ev.normalized_body
    assert ev.category in {"logistics", "weather", "operational"}
    assert ev.severity == "medium"  # unrecognized severity defaults
    assert ev.extraction_metadata["source_reliability"] == "1.00"  # clamped to [0,1]
    assert ev.extraction_metadata["adapter"] == "rss"
    assert "TW" in ev.countries
    assert "TWKHH" in ev.port_codes


def test_normalize_severity_and_reliability_and_language() -> None:
    assert normalize_severity("HIGH") == "high"
    assert normalize_severity(None) == "medium"
    assert normalize_severity("urgent", default="low") == "low"
    assert coerce_reliability("-0.5") == Decimal("0.00")
    assert coerce_reliability("not-a-number") is None
    assert coerce_reliability(None) is None
    assert detect_language("Port closure in Taiwan") == "en"
    assert detect_language("台風による港湾閉鎖") in {"ja", "zh"}
    assert detect_language("") == "und"


def test_find_related_events_scoring_and_self_exclusion() -> None:
    target = RelatedEventCandidate(
        event_id="e1",
        title="Kaohsiung port shutdown",
        category="logistics",
        countries=("TW",),
        port_codes=("TWKHH",),
        keywords=("port", "closure"),
        retrieved_at=datetime(2026, 12, 1, tzinfo=UTC),
    )
    candidates = [
        target,
        RelatedEventCandidate(
            event_id="e2",
            title="TWKHH berth closure update",
            category="logistics",
            countries=("TW",),
            port_codes=("TWKHH",),
            keywords=("port", "berth"),
            retrieved_at=datetime(2026, 12, 2, tzinfo=UTC),
        ),
        RelatedEventCandidate(
            event_id="e3",
            title="Unrelated festival",
            category="weather",
            countries=("US",),
            port_codes=(),
            keywords=("festival",),
        ),
    ]
    matches = find_related_events(target, candidates, limit=5)
    assert [m.event_id for m in matches] == ["e2"]
    assert "shared_port:TWKHH" in matches[0].reasons
    assert "shared_country:TW" in matches[0].reasons
    assert matches[0].similarity == Decimal("0.8750")  # (3+2+1+1)/8


# --- Domain: connector parsers ---


def test_parse_rss_feed_and_dtd_rejection() -> None:
    xml = """<?xml version="1.0"?>
    <rss version="2.0"><channel><title>Feed</title>
      <item><title>Kaohsiung port shutdown</title>
      <description>Berth closure at TWKHH, Taiwan.</description>
      <link>https://example.com/a</link><guid>guid-1</guid>
      <pubDate>Mon, 01 Dec 2026 08:00:00 GMT</pubDate></item>
      <item><title>Second story</title><description>Body two</description></item>
    </channel></rss>"""
    records = parse_rss_feed(xml)
    assert len(records) == 2
    assert records[0].title == "Kaohsiung port shutdown"
    assert records[0].external_id == "guid-1"
    assert records[0].source_url == "https://example.com/a"
    assert records[0].published_at is not None
    assert records[0].metadata["adapter"] == "rss"

    with pytest.raises(ValueError, match="DTD"):
        parse_rss_feed('<?xml version="1.0"?><!DOCTYPE rss [<!ENTITY x "y">]><rss/>')
    with pytest.raises(ValueError):
        parse_rss_feed("<not-closed")


def test_parse_json_and_gdelt_events() -> None:
    records = parse_json_events(
        {
            "events": [
                {
                    "id": "j1",
                    "title": "Hai Phong typhoon suspension",
                    "body": "VNHPH closed",
                    "severity": "HIGH",
                    "url": "https://example.com/vn",
                },
                {"title": ""},
                {"headline": "Second headline", "description": "dk"},
            ]
        }
    )
    assert len(records) == 2
    assert records[0].external_id == "j1"
    assert records[0].severity == "high"
    assert records[1].title == "Second headline"

    gdelt = parse_gdelt_articles(
        {
            "articles": [
                {
                    "title": "Shanghai congestion grows",
                    "url": "https://news.example.com/s",
                    "seendate": "20261201T080000Z",
                    "domain": "news.example.com",
                    "language": "English",
                }
            ]
        }
    )
    assert len(gdelt) == 1
    assert gdelt[0].metadata["adapter"] == "gdelt"
    assert gdelt[0].published_at is not None
    with pytest.raises(ValueError):
        parse_gdelt_articles({"nope": []})


def test_generate_synthetic_events_deterministic_and_clamped() -> None:
    first = generate_synthetic_events("src-123", "Synth", count=3, sequence=0)
    again = generate_synthetic_events("src-123", "Synth", count=3, sequence=0)
    assert [r.title for r in first] == [r.title for r in again]
    assert all(r.is_synthetic for r in first)
    assert all(r.title.startswith("Synthetic:") for r in first)
    clamped = generate_synthetic_events("s", "S", count=999, sequence=1)
    assert len(clamped) == 20


async def test_fetch_url_text_rejects_ssrf_and_bounds_payload() -> None:
    with pytest.raises(AuthorizationError):
        await fetch_url_text("http://127.0.0.1:8000/internal")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="x" * 5000)

    with pytest.raises(ConnectorFetchError, match="size limit"):
        await fetch_url_text(
            "https://example.com/feed",
            max_bytes=100,
            transport=httpx.MockTransport(handler),
        )


# --- Domain: RAG helpers ---


def test_chunk_hash_embedding_and_retrieval() -> None:
    body = (
        "Kaohsiung port closure playbook. Activate alternate routing via Taichung. " * 8
        + "Unrelated baking recipe for sourdough bread with flour and water."
    )
    chunks = chunk_document(body, max_chars=120, overlap=20)
    assert len(chunks) >= 2
    assert chunks[0].chunk_index == 0
    assert chunks[0].content_hash
    assert all(len(c.content) <= 140 for c in chunks)

    vec_a = hash_embedding("port closure kaohsiung")
    vec_b = hash_embedding("port closure kaohsiung")
    assert vec_a == vec_b
    assert len(vec_a) == 384
    norm = math.sqrt(sum(v * v for v in vec_a))
    assert norm == pytest.approx(1.0, abs=1e-4)
    assert cosine_similarity(vec_a, vec_b) == pytest.approx(1.0, abs=1e-4)
    assert cosine_similarity(vec_a, [0.0] * 384) == 0.0

    rag_chunks = [
        RagChunk(
            chunk_id="c1",
            document_id="d1",
            document_title="Playbook",
            source_ref="playbook:x",
            content="Kaohsiung port closure alternate routing playbook",
            embedding=tuple(hash_embedding("Kaohsiung port closure alternate routing")),
        ),
        RagChunk(
            chunk_id="c2",
            document_id="d2",
            document_title="Cookbook",
            source_ref="cook:y",
            content="Sourdough bread baking flour yeast recipe",
            embedding=tuple(hash_embedding("Sourdough bread baking flour yeast")),
        ),
    ]
    ranked = retrieve_chunks("Kaohsiung port closure routing", rag_chunks, top_k=5)
    assert ranked
    assert ranked[0].chunk.chunk_id == "c1"
    assert sanitize_excerpt("a\x00b", max_length=10) == "ab"


# --- Domain: monitoring rules ---


def test_evaluate_rule_types_and_cooldown() -> None:
    ctx = MonitoringContext(
        event_id="e1",
        event_title="Kaohsiung shutdown",
        event_category="logistics",
        event_severity="high",
        event_countries=("TW",),
        affected_supplier_count=3,
        critical_supplier_countries=("TW",),
        delayed_shipment_count=2,
        lowest_inventory_days=Decimal("3.50"),
        investigated_event_ids=(),
    )
    exposure = evaluate_rule(
        MonitorRuleSpec(
            id="r1",
            name="exposure",
            rule_type="exposure_threshold",
            threshold=Decimal("2"),
            params={"metric": "supplier_count"},
        ),
        ctx,
    )
    assert exposure.triggered is True

    critical = evaluate_rule(
        MonitorRuleSpec(id="r2", name="crit", rule_type="critical_supplier_region_event"), ctx
    )
    assert critical.triggered is True

    delay = evaluate_rule(
        MonitorRuleSpec(id="r3", name="delay", rule_type="shipment_delay", threshold=Decimal("1")),
        ctx,
    )
    assert delay.triggered is True

    inventory = evaluate_rule(
        MonitorRuleSpec(
            id="r4",
            name="inv",
            rule_type="inventory_below_safety",
            threshold=Decimal("7"),
        ),
        ctx,
    )
    assert inventory.triggered is True

    new_event = evaluate_rule(
        MonitorRuleSpec(id="r5", name="new", rule_type="new_event_for_investigation"), ctx
    )
    assert new_event.triggered is True

    quiet = evaluate_rule(
        MonitorRuleSpec(id="r6", name="off", rule_type="shipment_delay", enabled=False), ctx
    )
    assert quiet.triggered is False

    now = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
    assert should_suppress(last_triggered_at=now, now=now, cooldown_seconds=3600) is True
    assert (
        should_suppress(
            last_triggered_at=now - timedelta(seconds=7200),
            now=now,
            cooldown_seconds=3600,
        )
        is False
    )
    key_a = suppression_key("rule-1", "dedup:x", now, 3600)
    key_b = suppression_key("rule-1", "dedup:x", now + timedelta(seconds=10), 3600)
    key_c = suppression_key("rule-1", "dedup:x", now + timedelta(hours=2), 3600)
    assert key_a == key_b
    assert key_a != key_c


# --- Domain: reports csv ---


def test_render_csv_neutralizes_formula_cells() -> None:
    assert neutralize_csv_cell("=1+1") == "'=1+1"
    assert neutralize_csv_cell("+cmd") == "'+cmd"
    assert neutralize_csv_cell("@SUM(A1)") == "'@SUM(A1)"
    assert neutralize_csv_cell("plain") == "plain"
    assert neutralize_csv_cell(None) == ""
    assert neutralize_csv_cell(True) == "true"
    csv_text = render_csv(("title", "n"), [{"title": "=evil", "n": 1}])
    assert csv_text.splitlines()[0] == "title,n"
    assert "'=evil" in csv_text
    keys = {d.key for d in REPORT_CATALOG}
    assert keys == {
        "events",
        "suppliers",
        "exposure",
        "investigations",
        "scenarios",
        "recommendations",
        "monitoring",
        "decisions",
    }


# --- API: connector sync + detail ---


@pytest.mark.integration
async def test_connector_synthetic_sync_dedup_detail_related_and_manual_failure() -> None:
    db = await _make_db()
    try:
        app = create_app(settings=_cfg(), db_handle=db)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            hdr_a = await _register(client, "conn-a", "a@example.com")
            hdr_b = await _register(client, "conn-b", "b@example.com")

            src = await client.post(
                "/api/v1/sources",
                headers=hdr_a,
                json={
                    "name": "Synthetic feed",
                    "source_type": "synthetic",
                    "is_synthetic": True,
                    "reliability_score": "0.90",
                },
            )
            assert src.status_code == 201, src.text
            source_id = src.json()["id"]

            sync1 = await client.post(
                f"/api/v1/sources/{source_id}/sync", headers=hdr_a, json={"limit": 3}
            )
            assert sync1.status_code == 200, sync1.text
            body1 = sync1.json()
            assert body1["run"]["status"] == "succeeded"
            assert body1["run"]["fetched_count"] == 3
            assert body1["run"]["accepted_count"] == 3
            assert len(body1["events"]) == 3
            first_event = body1["events"][0]
            assert first_event["normalized_title"]
            assert first_event["source_reliability"] == "0.90"
            assert first_event["is_synthetic"] is True

            sync2 = await client.post(
                f"/api/v1/sources/{source_id}/sync", headers=hdr_a, json={"limit": 3}
            )
            body2 = sync2.json()
            # Synthetic feed rotates templates per run (sequence advances):
            # run 2 re-offers 1 already-seen template and 2 new ones.
            assert body2["run"]["fetched_count"] == 3
            assert body2["run"]["duplicate_count"] == 1
            assert body2["run"]["accepted_count"] == 2

            runs = await client.get(f"/api/v1/sources/{source_id}/runs", headers=hdr_a)
            assert runs.status_code == 200
            assert len(runs.json()) == 2

            # Manual related event sharing TWKHH/Taiwan logistics signals.
            related_ingest = await client.post(
                "/api/v1/events/ingest",
                headers=hdr_a,
                json={
                    "title": "TWKHH congestion bulletin",
                    "body": "Container congestion at Kaohsiung port in Taiwan delays freight.",
                    "severity": "medium",
                },
            )
            assert related_ingest.status_code == 201, related_ingest.text
            related_id = related_ingest.json()["id"]

            detail = await client.get(f"/api/v1/events/{first_event['id']}", headers=hdr_a)
            assert detail.status_code == 200, detail.text
            detail_body = detail.json()
            assert detail_body["event"]["id"] == first_event["id"]
            assert detail_body["source_name"] == "Synthetic feed"
            related_ids = {r["event_id"] for r in detail_body["related_events"]}
            assert related_id in related_ids

            related = await client.get(f"/api/v1/events/{first_event['id']}/related", headers=hdr_a)
            assert related.status_code == 200
            assert any(r["event_id"] == related_id for r in related.json())

            # Cross-tenant isolation.
            assert (
                await client.get(f"/api/v1/events/{first_event['id']}", headers=hdr_b)
            ).status_code == 404

            # Manual source sync failure is persisted, not an exception.
            manual = await client.post(
                "/api/v1/sources",
                headers=hdr_a,
                json={"name": "Manual", "source_type": "manual"},
            )
            assert manual.status_code == 201
            sync_manual = await client.post(
                f"/api/v1/sources/{manual.json()['id']}/sync", headers=hdr_a, json={}
            )
            assert sync_manual.status_code == 200
            assert sync_manual.json()["run"]["status"] == "failed"
            assert sync_manual.json()["source"]["status"] == "degraded"
            assert sync_manual.json()["source"]["consecutive_failures"] == 1
    finally:
        await db.dispose()


# --- API: context, RAG, exposure ---


@pytest.mark.integration
async def test_context_seed_documents_search_exposure_and_tenancy() -> None:
    db = await _make_db()
    try:
        app = create_app(settings=_cfg(), db_handle=db)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            hdr_a = await _register(client, "ctx-a", "ca@example.com")
            hdr_b = await _register(client, "ctx-b", "cb@example.com")

            seed = await client.post("/api/v1/imports/seed-intelligence-demo", headers=hdr_a)
            assert seed.status_code == 201, seed.text
            seed_body = seed.json()
            assert seed_body["is_synthetic"] is True
            assert seed_body["customers_created"] >= 1
            assert seed_body["documents_created"] >= 1

            customers = await client.get("/api/v1/customers", headers=hdr_a)
            assert customers.status_code == 200
            assert len(customers.json()) >= 1

            created_customer = await client.post(
                "/api/v1/customers",
                headers=hdr_a,
                json={"name": "Harbor Foods Ltd", "country_code": "US", "is_synthetic": True},
            )
            assert created_customer.status_code == 201

            warehouse = await client.post(
                "/api/v1/warehouses",
                headers=hdr_a,
                json={"code": "US-TX-01", "name": "Texas DC", "country_code": "US"},
            )
            assert warehouse.status_code == 201

            doc_payload = {
                "title": "Port Playbook",
                "doc_type": "playbook",
                "source_ref": "playbook:test-1",
                "content": "Kaohsiung TWKHH closure playbook: reroute via Taichung.",
                "is_synthetic": True,
            }
            doc1 = await client.post("/api/v1/documents", headers=hdr_a, json=doc_payload)
            assert doc1.status_code == 201, doc1.text
            assert doc1.json()["embedding_model"] == "hash-bow-v1"
            doc2 = await client.post("/api/v1/documents", headers=hdr_a, json=doc_payload)
            assert doc2.json()["id"] == doc1.json()["id"]  # idempotent by content hash

            search = await client.post(
                "/api/v1/documents/search",
                headers=hdr_a,
                json={"query": "Kaohsiung TWKHH closure reroute", "top_k": 5},
            )
            assert search.status_code == 200
            assert search.json()["results"], search.text
            assert search.json()["retrieval_mode"] == "hybrid_lexical_plus_hash-bow-v1"

            # Tenant B sees none of A's documents.
            docs_b = await client.get("/api/v1/documents", headers=hdr_b)
            assert docs_b.json() == []
            search_b = await client.post(
                "/api/v1/documents/search",
                headers=hdr_b,
                json={"query": "Kaohsiung TWKHH closure reroute", "top_k": 5},
            )
            assert search_b.json()["results"] == []
            assert (
                await client.delete(f"/api/v1/documents/{doc1.json()['id']}", headers=hdr_b)
            ).status_code == 404

            overview = await client.get("/api/v1/exposure/overview", headers=hdr_a)
            assert overview.status_code == 200, overview.text
            assert overview.json()["total_suppliers"] >= 1

            ev = await client.post(
                "/api/v1/events/ingest",
                headers=hdr_a,
                json={
                    "title": "Kaohsiung port shutdown disrupts TWKHH cargo",
                    "body": "Major berth closure in Taiwan blocks outbound shipments.",
                    "severity": "high",
                    "is_synthetic": True,
                },
            )
            assert ev.status_code == 201
            explain = await client.get(
                f"/api/v1/exposure/events/{ev.json()['id']}/explain", headers=hdr_a
            )
            assert explain.status_code == 200, explain.text
            explain_body = explain.json()
            assert explain_body["lineage_formula"] == "exposure_explain_v1"
            assert len(explain_body["matches"]) >= 1
            assert (
                await client.get(
                    f"/api/v1/exposure/events/{ev.json()['id']}/explain", headers=hdr_b
                )
            ).status_code == 404

            deleted = await client.delete(f"/api/v1/documents/{doc1.json()['id']}", headers=hdr_a)
            assert deleted.status_code == 204
    finally:
        await db.dispose()


# --- API: monitoring, ML, reports, reassessment ---


@pytest.mark.integration
async def test_monitoring_ml_reports_and_reassess_end_to_end() -> None:
    db = await _make_db()
    try:
        app = create_app(settings=_cfg(), db_handle=db)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            hdr = await _register(client, "full-a", "fulla@example.com")
            hdr_b = await _register(client, "full-b", "fullb@example.com")

            assert (
                await client.post("/api/v1/imports/seed-synthetic-demo", headers=hdr)
            ).status_code == 201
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
            event_id = ev.json()["id"]

            # Monitoring defaults + dedup/cooldown.
            rules = await client.get("/api/v1/monitoring/rules", headers=hdr)
            assert rules.status_code == 200
            assert len(rules.json()) == 5
            evaluate1 = await client.post(
                "/api/v1/monitoring/evaluate", headers=hdr, json={"event_id": event_id}
            )
            assert evaluate1.status_code == 200, evaluate1.text
            evaluate2 = await client.post(
                "/api/v1/monitoring/evaluate", headers=hdr, json={"event_id": event_id}
            )
            assert evaluate2.status_code == 200
            assert evaluate2.json()["triggered_alerts"] == 0

            alerts = await client.get("/api/v1/monitoring/alerts", headers=hdr)
            assert alerts.status_code == 200
            if alerts.json():
                alert_id = alerts.json()[0]["id"]
                ack = await client.post(
                    f"/api/v1/monitoring/alerts/{alert_id}/acknowledge", headers=hdr
                )
                assert ack.status_code == 200
                resolved = await client.post(
                    f"/api/v1/monitoring/alerts/{alert_id}/resolve", headers=hdr
                )
                assert resolved.status_code == 200
                assert resolved.json()["status"] == "resolved"
                notifications = await client.get(
                    f"/api/v1/monitoring/notifications?alert_id={alert_id}", headers=hdr
                )
                assert notifications.status_code == 200
                assert len(notifications.json()) >= 1
            alerts_b = await client.get("/api/v1/monitoring/alerts", headers=hdr_b)
            assert alerts_b.json() == []

            # ML: prediction requires promoted model; synthetic labelling explicit.
            blocked = await client.post(
                "/api/v1/predictions",
                headers=hdr_b,
                json={
                    "entity_type": "supplier",
                    "entity_id": "SUP-TW-001",
                    "lead_time_days": 30.0,
                    "on_time_rate": 0.8,
                    "active_disruption": True,
                },
            )
            assert blocked.status_code == 409

            candidate = await client.post("/api/v1/models/run-synthetic-baseline", headers=hdr)
            assert candidate.status_code == 201, candidate.text
            promoted = await client.post(
                f"/api/v1/models/{candidate.json()['id']}/promote", headers=hdr
            )
            assert promoted.status_code == 200, promoted.text

            prediction = await client.post(
                "/api/v1/predictions",
                headers=hdr,
                json={
                    "entity_type": "supplier",
                    "entity_id": "SUP-TW-001",
                    "lead_time_days": 30.0,
                    "on_time_rate": 0.8,
                    "active_disruption": True,
                    "horizon_days": 14,
                },
            )
            assert prediction.status_code == 201, prediction.text
            pred_body = prediction.json()
            assert pred_body["validation_scope"] == "synthetic_validation_only"
            assert pred_body["risk_category"] in {"low", "medium", "high", "critical"}
            assert pred_body["limitations"]
            listed = await client.get("/api/v1/predictions", headers=hdr)
            assert len(listed.json()) == 1
            fetched = await client.get(f"/api/v1/predictions/{pred_body['id']}", headers=hdr_b)
            assert fetched.status_code == 404

            # Reports: catalog, tenant JSON, CSV neutralization + audit.
            catalog = await client.get("/api/v1/reports/catalog", headers=hdr)
            assert catalog.status_code == 200
            assert len(catalog.json()["reports"]) == 8

            formula_event = await client.post(
                "/api/v1/events/ingest",
                headers=hdr,
                json={
                    "title": "=SUM(1+1) port bulletin",
                    "body": "Congestion bulletin for TWKHH shipping lanes in Taiwan.",
                    "severity": "low",
                },
            )
            assert formula_event.status_code == 201
            report = await client.get("/api/v1/reports/events", headers=hdr)
            assert report.status_code == 200
            assert report.json()["data_scope"] == "tenant_scoped"
            assert report.json()["row_count"] >= 2

            csv_res = await client.get("/api/v1/reports/events/csv", headers=hdr)
            assert csv_res.status_code == 200
            assert "'=SUM(1+1)" in csv_res.text

            report_b = await client.get("/api/v1/reports/events", headers=hdr_b)
            assert report_b.json()["row_count"] == 0

            # Investigation + reassessment (bounded graph stages persisted).
            inv = await client.post(
                "/api/v1/investigations",
                headers=hdr,
                json={"event_id": event_id, "disruption_days": 30},
            )
            assert inv.status_code == 201, inv.text
            inv_body = inv.json()
            assert inv_body["status"] == "decision_ready"
            assert inv_body["engine_mode"] == "MOCK_LLM"
            assert "precheck" in inv_body["stages_completed"]
            assert "synthesis" in inv_body["stages_completed"]

            reassess = await client.post(
                f"/api/v1/investigations/{inv_body['id']}/reassess",
                headers=hdr,
                json={"reason": "test_reassessment"},
            )
            assert reassess.status_code == 200, reassess.text
            reassess_body = reassess.json()
            assert reassess_body["id"] == inv_body["id"]
            assert reassess_body["heartbeat_at"] is not None
            assert reassess_body["stage"] == "completed"
            assert (
                await client.post(
                    f"/api/v1/investigations/{inv_body['id']}/reassess",
                    headers=hdr_b,
                    json={"reason": "cross_tenant"},
                )
            ).status_code == 404
    finally:
        await db.dispose()


async def test_fetch_url_text_follows_validated_redirect() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/start":
            return httpx.Response(302, headers={"Location": "https://example.com/final"})
        return httpx.Response(200, text="ok-body")

    result = await fetch_url_text(
        "https://example.com/start", transport=httpx.MockTransport(handler)
    )
    assert result == "ok-body"
