"use client";

import { useState, type FormEvent } from "react";
import {
  fetchEventCorroborations,
  fetchEventExposure,
  ingestEvent,
  reviewEvent,
  type EventCorroborationRow,
  type EventRow,
  type ExposureData,
} from "@/lib/api";
import { Badge, DetailDrawer, EmptyState, formatUsd, severityTone } from "./Primitives";

const CATEGORIES = [
  "all",
  "logistics",
  "geopolitical",
  "weather",
  "regulatory",
  "financial",
  "operational",
] as const;

export function IntelligenceFeedView({
  events,
  searchQuery,
  canWrite,
  submitting,
  onInvestigate,
  onIngestSample,
  onRefresh,
  onError,
}: {
  events: EventRow[];
  searchQuery: string;
  canWrite: boolean;
  submitting: boolean;
  onInvestigate: (eventId: string) => void;
  onIngestSample: () => void;
  onRefresh: () => Promise<void>;
  onError: (msg: string) => void;
}) {
  const [category, setCategory] = useState<string>("all");
  const [selected, setSelected] = useState<EventRow | null>(null);
  const [exposure, setExposure] = useState<ExposureData | null>(null);
  const [corroborations, setCorroborations] = useState<EventCorroborationRow[]>([]);
  const [loadingExposure, setLoadingExposure] = useState(false);

  const [showIngest, setShowIngest] = useState(false);
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [severity, setSeverity] = useState<"low" | "medium" | "high" | "critical">("high");

  const filtered = events.filter((ev) => {
    const matchesCat = category === "all" || ev.category === category;
    const q = searchQuery.trim().toLowerCase();
    const matchesQ =
      !q ||
      ev.title.toLowerCase().includes(q) ||
      ev.countries.some((c) => c.toLowerCase().includes(q)) ||
      ev.port_codes.some((p) => p.toLowerCase().includes(q));
    return matchesCat && matchesQ;
  });

  async function openDrawer(ev: EventRow) {
    setSelected(ev);
    setExposure(null);
    setCorroborations([]);
    setLoadingExposure(true);
    try {
      const [data, corrobRows] = await Promise.all([
        fetchEventExposure(ev.id),
        fetchEventCorroborations(ev.id).catch(() => []),
      ]);
      setExposure(data);
      setCorroborations(corrobRows);
    } catch (err) {
      onError(err instanceof Error ? err.message : "Failed to load exposure mapping.");
    } finally {
      setLoadingExposure(false);
    }
  }

  async function handleIngestSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    try {
      await ingestEvent({ title, body, severity, is_synthetic: true });
      setTitle("");
      setBody("");
      setShowIngest(false);
      await onRefresh();
    } catch (err) {
      onError(err instanceof Error ? err.message : "Event ingestion failed.");
    }
  }

  async function handleReview(
    eventId: string,
    status: "confirmed" | "dismissed" | "needs_follow_up",
  ) {
    try {
      const updated = await reviewEvent(eventId, status);
      setSelected(updated);
      await onRefresh();
    } catch (err) {
      onError(err instanceof Error ? err.message : "Review update failed.");
    }
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <div className="panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">External Intelligence Feed</h2>
            <p className="panel-sub">
              Normalized, deduplicated, corroborated, prompt-injection screened signals (GDELT bulk,
              RSS, JSON &amp; synthetic)
            </p>
          </div>
          {canWrite && (
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                onClick={() => setShowIngest((v) => !v)}
              >
                {showIngest ? "Close form" : "+ Manual Signal"}
              </button>
              <button
                type="button"
                className="btn btn-sm"
                disabled={submitting}
                onClick={onIngestSample}
              >
                Ingest Synthetic Port Signal
              </button>
            </div>
          )}
        </div>

        <div className="chip-row" style={{ marginBottom: 12 }}>
          {CATEGORIES.map((cat) => (
            <button
              key={cat}
              type="button"
              className={`chip ${category === cat ? "active" : ""}`}
              onClick={() => setCategory(cat)}
            >
              {cat}
            </button>
          ))}
        </div>

        {showIngest && (
          <form
            onSubmit={(e) => void handleIngestSubmit(e)}
            className="panel"
            style={{ background: "var(--bg-elevated)", marginBottom: 14 }}
          >
            <div className="field">
              <label htmlFor="ev-title">Signal Headline</label>
              <input
                id="ev-title"
                required
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g., Kaohsiung port shutdown disrupts TWKHH cargo"
              />
            </div>
            <div className="field">
              <label htmlFor="ev-body">Untrusted Source Text (screened on ingest)</label>
              <textarea
                id="ev-body"
                required
                rows={3}
                value={body}
                onChange={(e) => setBody(e.target.value)}
              />
            </div>
            <div className="field" style={{ maxWidth: 200 }}>
              <label htmlFor="ev-sev">Event Severity</label>
              <select
                id="ev-sev"
                value={severity}
                onChange={(e) =>
                  setSeverity(e.target.value as "low" | "medium" | "high" | "critical")
                }
              >
                <option value="low">low</option>
                <option value="medium">medium</option>
                <option value="high">high</option>
                <option value="critical">critical</option>
              </select>
            </div>
            <button type="submit" className="btn btn-sm">
              Ingest Signal (labelled synthetic)
            </button>
          </form>
        )}

        {filtered.length === 0 ? (
          <EmptyState
            title="No matching signals"
            description="Ingest a signal or adjust category/search filters to inspect incoming intelligence."
          />
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Headline</th>
                  <th>Category / Severity</th>
                  <th>Entities</th>
                  <th>Safety &amp; Dedup</th>
                  <th>Review</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((ev) => (
                  <tr key={ev.id}>
                    <td>
                      <button
                        type="button"
                        onClick={() => void openDrawer(ev)}
                        style={{
                          background: "none",
                          border: 0,
                          color: "var(--text)",
                          fontWeight: 600,
                          cursor: "pointer",
                          textAlign: "left",
                          padding: 0,
                        }}
                      >
                        {ev.title}
                      </button>
                      <div className="mono" style={{ color: "var(--muted)", marginTop: 2 }}>
                        retrieved{" "}
                        {new Date(ev.retrieved_at).toISOString().slice(0, 16).replace("T", " ")}Z
                      </div>
                    </td>
                    <td>
                      <div style={{ display: "flex", gap: 4, flexWrap: "wrap" }}>
                        <Badge tone={severityTone(ev.severity)}>{ev.severity}</Badge>
                        <Badge tone="neutral">{ev.category}</Badge>
                      </div>
                    </td>
                    <td className="mono">
                      {[...ev.countries, ...ev.port_codes].join(", ") || "—"}
                    </td>
                    <td>
                      <div style={{ display: "flex", gap: 4, flexWrap: "wrap" }}>
                        {ev.prompt_injection_suspected ? (
                          <Badge tone="crit">injection fenced</Badge>
                        ) : (
                          <Badge tone="ok">clean</Badge>
                        )}
                        {ev.duplicate_count > 0 && (
                          <Badge tone="info">{ev.duplicate_count} dup</Badge>
                        )}
                        {ev.is_synthetic && <Badge tone="warn">synthetic</Badge>}
                      </div>
                    </td>
                    <td>
                      <Badge tone={ev.review_status === "confirmed" ? "ok" : "neutral"}>
                        {ev.review_status}
                      </Badge>
                    </td>
                    <td>
                      <div style={{ display: "flex", gap: 6 }}>
                        <button
                          type="button"
                          className="btn btn-ghost btn-sm"
                          onClick={() => void openDrawer(ev)}
                        >
                          Exposure
                        </button>
                        {canWrite && (
                          <button
                            type="button"
                            className="btn btn-sm"
                            disabled={submitting}
                            onClick={() => onInvestigate(ev.id)}
                          >
                            Investigate
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {selected && (
        <DetailDrawer
          title={selected.title}
          subtitle={`${selected.category} · ${selected.severity} · fingerprint ${selected.fingerprint.slice(0, 12)}`}
          onClose={() => setSelected(null)}
        >
          <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
            <Badge tone={severityTone(selected.severity)}>{selected.severity}</Badge>
            <Badge tone="neutral">{selected.review_status}</Badge>
            {selected.prompt_injection_suspected && (
              <Badge tone="crit">prompt injection detected &amp; redacted</Badge>
            )}
            {selected.is_synthetic && <Badge tone="warn">synthetic fixture</Badge>}
            {selected.corroboration_status && (
              <Badge tone={selected.corroboration_status === "corroborated" ? "ok" : "neutral"}>
                {selected.corroboration_status} ({selected.independent_source_count ?? 1} src)
              </Badge>
            )}
          </div>

          <dl className="dl-kv">
            <dt>Countries</dt>
            <dd className="mono">{selected.countries.join(", ") || "None detected"}</dd>
            <dt>Port Codes</dt>
            <dd className="mono">{selected.port_codes.join(", ") || "None detected"}</dd>
            <dt>Corroboration</dt>
            <dd className="num">{selected.corroboration_score ?? "—"}</dd>
            <dt>Published</dt>
            <dd className="mono">{selected.published_at ?? "Not provided"}</dd>
            <dt>Retrieved</dt>
            <dd className="mono">{selected.retrieved_at}</dd>
          </dl>

          {corroborations.length > 0 && (
            <div className="panel" style={{ background: "var(--surface)" }}>
              <h3 className="panel-title" style={{ marginBottom: 8 }}>
                Corroborating Observations ({corroborations.length})
              </h3>
              <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                {corroborations.map((obs) => (
                  <div key={obs.id} className="item-row" style={{ cursor: "default" }}>
                    <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                      <strong className="mono">{obs.source_domain ?? obs.source_key}</strong>
                      <Badge tone={obs.match_kind === "origin" ? "info" : "ok"}>
                        {obs.match_kind} · rel {obs.reliability_score} · sim {obs.similarity_score}
                      </Badge>
                    </div>
                    <span style={{ fontSize: 12, color: "var(--text-secondary)" }}>
                      {obs.observed_title}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {canWrite && (
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => void handleReview(selected.id, "confirmed")}
              >
                Confirm
              </button>
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                onClick={() => void handleReview(selected.id, "needs_follow_up")}
              >
                Needs Follow-Up
              </button>
              <button
                type="button"
                className="btn btn-danger btn-sm"
                onClick={() => void handleReview(selected.id, "dismissed")}
              >
                Dismiss
              </button>
            </div>
          )}

          <div className="panel" style={{ background: "var(--surface)" }}>
            <h3 className="panel-title" style={{ marginBottom: 8 }}>
              Deterministic Exposure Mapping
            </h3>
            {loadingExposure ? (
              <p className="panel-sub" role="status">
                Computing exposure against tenant supply chain…
              </p>
            ) : exposure ? (
              <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                <dl className="dl-kv">
                  <dt>Overall Confidence</dt>
                  <dd className="num">{exposure.overall_confidence}</dd>
                  <dt>Affected POs</dt>
                  <dd className="num">
                    {exposure.affected_po_count} ({formatUsd(exposure.affected_po_value)})
                  </dd>
                  <dt>Affected SKUs</dt>
                  <dd className="mono">{exposure.affected_sku_codes.join(", ") || "None"}</dd>
                </dl>
                {exposure.affected_suppliers.length === 0 ? (
                  <p className="panel-sub">Zero matching tenant suppliers identified.</p>
                ) : (
                  exposure.affected_suppliers.map((sup) => (
                    <div key={sup.supplier_id} className="item-row" style={{ cursor: "default" }}>
                      <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                        <strong>{sup.supplier_name}</strong>
                        <Badge tone={sup.exposure_type === "direct" ? "crit" : "warn"}>
                          {sup.exposure_type} · {sup.confidence}
                        </Badge>
                      </div>
                      <span className="mono" style={{ color: "var(--muted)" }}>
                        {sup.reasons.join(" · ")}
                      </span>
                    </div>
                  ))
                )}
                {exposure.gaps.length > 0 && (
                  <div className="banner banner-warn">
                    {exposure.gaps.length} supplier(s) lack location metadata — exposure unknown.
                  </div>
                )}
              </div>
            ) : (
              <p className="panel-sub">Exposure unavailable.</p>
            )}
          </div>
        </DetailDrawer>
      )}
    </div>
  );
}
