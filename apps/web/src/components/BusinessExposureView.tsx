"use client";

import { useCallback, useEffect, useState } from "react";
import {
  fetchExposureExplanation,
  fetchExposureOverview,
  fetchEventDetail,
  type EventDetail,
  type EventRow,
  type ExposureExplanation,
  type ExposureOverview,
} from "@/lib/api";
import { Badge, EmptyState, formatUsd, severityTone } from "./Primitives";

export function BusinessExposureView({
  events,
  onError,
}: {
  events: EventRow[];
  onError: (message: string | null) => void;
}) {
  const [overview, setOverview] = useState<ExposureOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [selectedEventId, setSelectedEventId] = useState<string>("");
  const [explanation, setExplanation] = useState<ExposureExplanation | null>(null);
  const [detail, setDetail] = useState<EventDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const loadOverview = useCallback(async () => {
    setLoading(true);
    try {
      setOverview(await fetchExposureOverview());
      onError(null);
    } catch (err) {
      onError(err instanceof Error ? err.message : "Failed to load exposure overview");
    } finally {
      setLoading(false);
    }
  }, [onError]);

  useEffect(() => {
    void loadOverview();
  }, [loadOverview]);

  useEffect(() => {
    if (!selectedEventId) {
      setExplanation(null);
      setDetail(null);
      return;
    }
    let active = true;
    setDetailLoading(true);
    Promise.all([fetchExposureExplanation(selectedEventId), fetchEventDetail(selectedEventId)])
      .then(([exp, det]) => {
        if (!active) return;
        setExplanation(exp);
        setDetail(det);
      })
      .catch((err: unknown) => {
        if (active) {
          onError(err instanceof Error ? err.message : "Failed to load exposure explanation");
        }
      })
      .finally(() => {
        if (active) setDetailLoading(false);
      });
    return () => {
      active = false;
    };
  }, [selectedEventId, onError]);

  if (loading) {
    return (
      <div className="panel" role="status">
        <p style={{ margin: 0, color: "var(--muted)" }}>Loading business exposure…</p>
      </div>
    );
  }

  if (!overview || overview.total_suppliers === 0) {
    return (
      <EmptyState
        title="No supplier exposure yet"
        description="Seed the synthetic supply chain or import suppliers and purchase orders, then exposure is computed deterministically from persisted records."
      />
    );
  }

  return (
    <div style={{ display: "grid", gap: 16 }}>
      <div className="kpi-grid">
        <div className="kpi-card">
          <span className="kpi-label">Suppliers</span>
          <span className="kpi-value">{overview.total_suppliers}</span>
          <span className="kpi-meta">tenant-scoped master data</span>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">Open PO exposure</span>
          <span className="kpi-value">{overview.total_open_po_count}</span>
          <span className="kpi-meta">{formatUsd(overview.total_open_po_value)} at risk</span>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">Delayed shipments</span>
          <span className="kpi-value">{overview.delayed_shipment_count}</span>
          <span className="kpi-meta">delayed or customs hold</span>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">Generated</span>
          <span className="kpi-value" style={{ fontSize: 14 }}>
            {new Date(overview.generated_at).toLocaleTimeString()}
          </span>
          <span className="kpi-meta">live deterministic computation</span>
        </div>
      </div>

      <section className="panel">
        <div className="panel-header">
          <span className="panel-title">Supplier Exposure Ranking</span>
          <span className="panel-sub">sorted by open PO value</span>
        </div>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Supplier</th>
                <th>Country</th>
                <th>Criticality</th>
                <th className="num">Open POs</th>
                <th className="num">Open value</th>
                <th className="num">Delayed</th>
                <th className="num">Lowest coverage</th>
                <th>Risk flags</th>
              </tr>
            </thead>
            <tbody>
              {overview.suppliers.map((s) => (
                <tr key={s.supplier_id}>
                  <td>{s.supplier_name}</td>
                  <td className="mono">{s.country_code ?? "—"}</td>
                  <td>
                    <Badge tone={severityTone(s.criticality)}>{s.criticality}</Badge>
                  </td>
                  <td className="num">{s.open_po_count}</td>
                  <td className="num">{formatUsd(s.open_po_value)}</td>
                  <td className="num">{s.delayed_shipment_count}</td>
                  <td className="num">
                    {s.lowest_coverage_days === null ? "—" : `${String(s.lowest_coverage_days)}d`}
                  </td>
                  <td>
                    {s.risk_flags.length === 0
                      ? "—"
                      : s.risk_flags.map((flag) => (
                          <Badge key={flag} tone="warn">
                            {flag}
                          </Badge>
                        ))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel">
        <div className="panel-header">
          <span className="panel-title">Event Exposure Explanation</span>
          <span className="panel-sub">lineage: contracts, POs, commitments</span>
        </div>
        {events.length === 0 ? (
          <p style={{ margin: 0, color: "var(--muted)" }}>
            No events ingested yet — ingest or sync a signal first.
          </p>
        ) : (
          <>
            <div className="field" style={{ maxWidth: 520 }}>
              <label htmlFor="exposure-event">Event</label>
              <select
                id="exposure-event"
                value={selectedEventId}
                onChange={(e) => setSelectedEventId(e.target.value)}
              >
                <option value="">Select an event…</option>
                {events.map((e) => (
                  <option key={e.id} value={e.id}>
                    {e.title} ({e.severity})
                  </option>
                ))}
              </select>
            </div>
            {detailLoading && <p role="status">Loading explanation…</p>}
            {explanation && (
              <div style={{ display: "grid", gap: 12 }}>
                <p style={{ margin: 0 }}>
                  <Badge tone="info">formula {explanation.lineage_formula}</Badge>{" "}
                  <Badge tone="neutral">confidence {String(explanation.overall_confidence)}</Badge>{" "}
                  total open PO value {formatUsd(explanation.total_open_po_value)}
                  {explanation.total_customer_commitment_quantity !== null &&
                    ` · commitments ${String(explanation.total_customer_commitment_quantity)} units`}
                </p>
                {explanation.matches.length === 0 ? (
                  <p style={{ margin: 0, color: "var(--muted)" }}>
                    No supplier matches for this event.
                  </p>
                ) : (
                  <div className="table-wrap">
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>Supplier</th>
                          <th>Type</th>
                          <th>Confidence</th>
                          <th className="num">Open POs</th>
                          <th>SKUs</th>
                          <th>Contracts</th>
                          <th>Reasons</th>
                        </tr>
                      </thead>
                      <tbody>
                        {explanation.matches.map((m) => (
                          <tr key={m.supplier_id}>
                            <td>{m.supplier_name}</td>
                            <td>{m.exposure_type}</td>
                            <td className="num">{String(m.confidence)}</td>
                            <td className="num">{m.open_po_count}</td>
                            <td className="mono">{m.affected_sku_codes.join(", ") || "—"}</td>
                            <td className="mono">{m.active_contract_refs.join(", ") || "—"}</td>
                            <td>{m.reasons.join("; ")}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
                {explanation.gaps.length > 0 && (
                  <p style={{ margin: 0, color: "var(--muted)" }}>
                    Gaps:{" "}
                    {explanation.gaps.map((g) => `${g.entity_type}:${g.missing_reason}`).join("; ")}
                  </p>
                )}
                {detail && (
                  <div className="panel panel-tight">
                    <div className="panel-header">
                      <span className="panel-title">Event Detail</span>
                      <Badge tone="neutral">
                        lang {detail.language} · reliability{" "}
                        {detail.source_reliability === null
                          ? "n/a"
                          : String(detail.source_reliability)}
                      </Badge>
                    </div>
                    <p style={{ margin: "0 0 8px" }}>{detail.sanitized_body}</p>
                    {detail.related_events.length > 0 && (
                      <p style={{ margin: 0, color: "var(--muted)" }}>
                        Related:{" "}
                        {detail.related_events
                          .map((r) => `${r.title} (${String(r.similarity)})`)
                          .join("; ")}
                      </p>
                    )}
                  </div>
                )}
              </div>
            )}
          </>
        )}
      </section>
    </div>
  );
}
