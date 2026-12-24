"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  createCustomer,
  createDocument,
  createEventSource,
  deleteDocument,
  fetchCustomers,
  fetchDocuments,
  fetchEventSources,
  fetchSourceRuns,
  fetchWarehouses,
  searchDocuments,
  seedIntelligenceDemo,
  syncEventSource,
  type ConnectorRunRow,
  type CustomerRow,
  type DocumentRow,
  type DocumentSearchResponse,
  type EventSourceRow,
  type WarehouseRow,
} from "@/lib/api";
import { Badge } from "./Primitives";

export function SettingsView({
  canWrite,
  canAdmin,
  onRefresh,
  onError,
}: {
  canWrite: boolean;
  canAdmin: boolean;
  onRefresh: () => void | Promise<void>;
  onError: (message: string | null) => void;
}) {
  const [sources, setSources] = useState<EventSourceRow[]>([]);
  const [runsBySource, setRunsBySource] = useState<Record<string, ConnectorRunRow[]>>({});
  const [documents, setDocuments] = useState<DocumentRow[]>([]);
  const [customers, setCustomers] = useState<CustomerRow[]>([]);
  const [warehouses, setWarehouses] = useState<WarehouseRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [statusLine, setStatusLine] = useState<string | null>(null);

  const [sourceName, setSourceName] = useState("Synthetic demo feed");
  const [docTitle, setDocTitle] = useState("Kaohsiung playbook");
  const [docContent, setDocContent] = useState(
    "Kaohsiung TWKHH closure playbook: reroute via Taichung and expedite critical SKUs.",
  );
  const [searchQuery, setSearchQuery] = useState("Kaohsiung TWKHH closure");
  const [searchResult, setSearchResult] = useState<DocumentSearchResponse | null>(null);
  const [customerName, setCustomerName] = useState("");

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const [srcs, docs, custs, whs] = await Promise.all([
        fetchEventSources(),
        fetchDocuments(),
        fetchCustomers(),
        fetchWarehouses(),
      ]);
      setSources(srcs);
      setDocuments(docs);
      setCustomers(custs);
      setWarehouses(whs);
      onError(null);
    } catch (err) {
      onError(err instanceof Error ? err.message : "Failed to load settings data");
    } finally {
      setLoading(false);
    }
  }, [onError]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  async function withBusy(fn: () => Promise<void>) {
    setBusy(true);
    try {
      await fn();
      onError(null);
    } catch (err) {
      onError(err instanceof Error ? err.message : "Operation failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleCreateSource(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    await withBusy(async () => {
      await createEventSource({
        name: sourceName.trim(),
        source_type: "synthetic",
        reliability_score: "0.85",
        is_synthetic: true,
      });
      setStatusLine("Synthetic source created. Use Sync to ingest deterministic demo events.");
      await refresh();
    });
  }

  async function handleSync(sourceId: string) {
    await withBusy(async () => {
      const result = await syncEventSource(sourceId, 3);
      setStatusLine(
        `Sync ${result.run.status}: fetched ${result.run.fetched_count}, accepted ${result.run.accepted_count}, duplicates ${result.run.duplicate_count}.`,
      );
      const runs = await fetchSourceRuns(sourceId);
      setRunsBySource((prev) => ({ ...prev, [sourceId]: runs }));
      await refresh();
      await onRefresh();
    });
  }

  async function handleSeed() {
    await withBusy(async () => {
      await seedIntelligenceDemo();
      setStatusLine("Synthetic intelligence context seeded (customers, contracts, documents).");
      await refresh();
      await onRefresh();
    });
  }

  async function handleCreateDocument(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    await withBusy(async () => {
      const doc = await createDocument({
        title: docTitle.trim(),
        doc_type: "playbook",
        source_ref: `playbook:${docTitle
          .trim()
          .toLowerCase()
          .replace(/[^a-z0-9]+/g, "-")}`,
        content: docContent,
        is_synthetic: true,
      });
      setStatusLine(`Document stored with ${doc.chunk_count} chunk(s) (${doc.embedding_model}).`);
      await refresh();
    });
  }

  async function handleSearch(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    await withBusy(async () => {
      setSearchResult(await searchDocuments(searchQuery, 5));
    });
  }

  async function handleCreateCustomer(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    await withBusy(async () => {
      await createCustomer({ name: customerName.trim() });
      setCustomerName("");
      await refresh();
    });
  }

  if (loading) {
    return (
      <div className="panel" role="status">
        <p style={{ margin: 0, color: "var(--muted)" }}>Loading connectors and knowledge base…</p>
      </div>
    );
  }

  return (
    <div style={{ display: "grid", gap: 16 }}>
      {statusLine && (
        <p className="banner banner-ok" role="status">
          {statusLine}
        </p>
      )}

      <section className="panel">
        <div className="panel-header">
          <span className="panel-title">Event Connectors</span>
          <span className="panel-sub">RSS · JSON · GDELT · synthetic (SSRF-guarded fetch)</span>
        </div>
        {sources.length === 0 ? (
          <p style={{ margin: 0, color: "var(--muted)" }}>No sources registered yet.</p>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Source</th>
                  <th>Type</th>
                  <th>Status</th>
                  <th className="num">Reliability</th>
                  <th>Last polled</th>
                  <th>Last error</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {sources.map((src) => (
                  <tr key={src.id}>
                    <td>{src.name}</td>
                    <td className="mono">{src.source_type}</td>
                    <td>
                      <Badge tone={src.status === "active" ? "ok" : "warn"}>{src.status}</Badge>
                    </td>
                    <td className="num">{String(src.reliability_score)}</td>
                    <td className="mono">
                      {src.last_polled_at ? new Date(src.last_polled_at).toLocaleString() : "—"}
                    </td>
                    <td>{src.last_error ?? "—"}</td>
                    <td>
                      {canWrite && (
                        <button
                          type="button"
                          className="btn btn-ghost btn-sm"
                          disabled={busy}
                          onClick={() => void handleSync(src.id)}
                        >
                          Sync now
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {Object.values(runsBySource).flat().length > 0 && (
          <div className="table-wrap" style={{ marginTop: 12 }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>Run status</th>
                  <th className="num">Fetched</th>
                  <th className="num">Accepted</th>
                  <th className="num">Duplicates</th>
                  <th className="num">Errors</th>
                  <th>Started</th>
                </tr>
              </thead>
              <tbody>
                {Object.values(runsBySource)
                  .flat()
                  .slice(0, 10)
                  .map((run) => (
                    <tr key={run.id}>
                      <td>{run.status}</td>
                      <td className="num">{run.fetched_count}</td>
                      <td className="num">{run.accepted_count}</td>
                      <td className="num">{run.duplicate_count}</td>
                      <td className="num">{run.error_count}</td>
                      <td className="mono">{new Date(run.started_at).toLocaleString()}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        )}
        {canWrite && (
          <form
            onSubmit={(e) => void handleCreateSource(e)}
            style={{ display: "flex", gap: 12, alignItems: "flex-end", marginTop: 12 }}
          >
            <div className="field">
              <label htmlFor="source-name">New synthetic source name</label>
              <input
                id="source-name"
                required
                value={sourceName}
                onChange={(e) => setSourceName(e.target.value)}
              />
            </div>
            <button
              type="submit"
              className="btn btn-sm"
              disabled={busy}
              style={{ marginBottom: 12 }}
            >
              Create source
            </button>
          </form>
        )}
      </section>

      <section className="panel">
        <div className="panel-header">
          <span className="panel-title">Business Context</span>
          <span className="panel-sub">
            customers {customers.length} · warehouses {warehouses.length}
          </span>
          {canAdmin && (
            <button
              type="button"
              className="btn btn-sm"
              disabled={busy}
              onClick={() => void handleSeed()}
            >
              Seed synthetic context
            </button>
          )}
        </div>
        {customers.length > 0 && (
          <p style={{ margin: "0 0 8px" }}>{customers.map((c) => c.name).join(", ")}</p>
        )}
        {canWrite && (
          <form
            onSubmit={(e) => void handleCreateCustomer(e)}
            style={{ display: "flex", gap: 12, alignItems: "flex-end" }}
          >
            <div className="field">
              <label htmlFor="customer-name">New customer</label>
              <input
                id="customer-name"
                required
                value={customerName}
                onChange={(e) => setCustomerName(e.target.value)}
              />
            </div>
            <button
              type="submit"
              className="btn btn-sm"
              disabled={busy}
              style={{ marginBottom: 12 }}
            >
              Add customer
            </button>
          </form>
        )}
      </section>

      <section className="panel">
        <div className="panel-header">
          <span className="panel-title">Knowledge Base (RAG)</span>
          <span className="panel-sub">tenant-scoped chunks · lexical + hash-bow-v1 vectors</span>
        </div>
        {documents.length === 0 ? (
          <p style={{ margin: 0, color: "var(--muted)" }}>No documents ingested yet.</p>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Document</th>
                  <th>Type</th>
                  <th className="num">Chunks</th>
                  <th>Embedding model</th>
                  <th>Synthetic</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {documents.map((doc) => (
                  <tr key={doc.id}>
                    <td>{doc.title}</td>
                    <td className="mono">{doc.doc_type}</td>
                    <td className="num">{doc.chunk_count}</td>
                    <td className="mono">{doc.embedding_model}</td>
                    <td>{doc.is_synthetic ? "yes" : "no"}</td>
                    <td>
                      {canWrite && (
                        <button
                          type="button"
                          className="btn btn-ghost btn-sm"
                          disabled={busy}
                          onClick={() =>
                            void withBusy(async () => {
                              await deleteDocument(doc.id);
                              await refresh();
                            })
                          }
                        >
                          Delete
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {canWrite && (
          <form
            onSubmit={(e) => void handleCreateDocument(e)}
            style={{ display: "grid", gap: 10, marginTop: 14 }}
          >
            <div className="field">
              <label htmlFor="doc-title">Document title</label>
              <input
                id="doc-title"
                required
                value={docTitle}
                onChange={(e) => setDocTitle(e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="doc-content">Content</label>
              <textarea
                id="doc-content"
                required
                rows={4}
                value={docContent}
                onChange={(e) => setDocContent(e.target.value)}
              />
            </div>
            <div>
              <button type="submit" className="btn btn-sm" disabled={busy}>
                Ingest document
              </button>
            </div>
          </form>
        )}
        <form
          onSubmit={(e) => void handleSearch(e)}
          style={{ display: "flex", gap: 12, alignItems: "flex-end", marginTop: 14 }}
        >
          <div className="field" style={{ flex: 1 }}>
            <label htmlFor="doc-search">Search knowledge base</label>
            <input
              id="doc-search"
              required
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />
          </div>
          <button type="submit" className="btn btn-sm" disabled={busy} style={{ marginBottom: 12 }}>
            Search
          </button>
        </form>
        {searchResult && (
          <div style={{ marginTop: 12 }}>
            <p style={{ margin: "0 0 8px" }}>
              <Badge tone="info">{searchResult.retrieval_mode}</Badge> {searchResult.results.length}{" "}
              result(s)
            </p>
            {searchResult.results.map((r) => (
              <div key={r.chunk_id} className="panel panel-tight" style={{ marginBottom: 8 }}>
                <p style={{ margin: "0 0 4px" }}>
                  <strong>{r.document_title}</strong> · chunk {r.chunk_index} · score{" "}
                  {r.combined_score.toFixed(3)}
                </p>
                <p style={{ margin: 0, color: "var(--muted)" }}>{r.excerpt}</p>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
