"use client";

import { useState } from "react";
import type { AuditRow } from "@/lib/api";
import { Badge, DetailDrawer, EmptyState } from "./Primitives";

export function AuditGovernanceView({
  audit,
  searchQuery,
  role,
}: {
  audit: AuditRow[];
  searchQuery: string;
  role: string;
}) {
  const [selected, setSelected] = useState<AuditRow | null>(null);
  const [outcomeFilter, setOutcomeFilter] = useState<"all" | "success" | "failure">("all");

  if (role === "viewer") {
    return (
      <EmptyState
        title="Audit explorer restricted"
        description="Your current role (viewer) does not have permission to inspect tenant audit events."
      />
    );
  }

  const q = searchQuery.trim().toLowerCase();
  const filtered = audit.filter((row) => {
    const matchesOutcome = outcomeFilter === "all" || row.outcome === outcomeFilter;
    const matchesQ =
      !q ||
      row.event_type.toLowerCase().includes(q) ||
      row.correlation_id.toLowerCase().includes(q) ||
      (row.payload_hash ?? "").toLowerCase().includes(q);
    return matchesOutcome && matchesQ;
  });

  return (
    <div className="panel">
      <div className="panel-header">
        <div>
          <h2 className="panel-title">Audit &amp; Governance Explorer ({filtered.length})</h2>
          <p className="panel-sub">
            Secret-scrubbed, correlation-linked trail of authentication, ingestion, policy &amp;
            execution records
          </p>
        </div>
        <div className="chip-row">
          {(["all", "success", "failure"] as const).map((o) => (
            <button
              key={o}
              type="button"
              className={`chip ${outcomeFilter === o ? "active" : ""}`}
              onClick={() => setOutcomeFilter(o)}
            >
              {o}
            </button>
          ))}
        </div>
      </div>

      {filtered.length === 0 ? (
        <EmptyState
          title="No matching audit records"
          description="Actions performed in the workspace emit persisted audit events automatically."
        />
      ) : (
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Timestamp (UTC)</th>
                <th>Event Type</th>
                <th>Outcome</th>
                <th>Actor</th>
                <th>Correlation ID</th>
                <th>Payload Hash</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((row) => (
                <tr key={row.id} onClick={() => setSelected(row)} style={{ cursor: "pointer" }}>
                  <td className="mono" style={{ color: "var(--muted)" }}>
                    {new Date(row.created_at).toISOString().slice(0, 19).replace("T", " ")}Z
                  </td>
                  <td className="mono">{row.event_type}</td>
                  <td>
                    <Badge tone={row.outcome === "success" ? "ok" : "crit"}>{row.outcome}</Badge>
                  </td>
                  <td className="mono" style={{ color: "var(--muted)" }}>
                    {row.actor_user_id ? row.actor_user_id.slice(0, 8) : "system"}
                  </td>
                  <td className="mono">{row.correlation_id.slice(0, 12)}</td>
                  <td className="mono" style={{ color: "var(--accent)" }}>
                    {row.payload_hash ? `${row.payload_hash.slice(0, 10)}…` : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {selected && (
        <DetailDrawer
          title={selected.event_type}
          subtitle={selected.created_at}
          onClose={() => setSelected(null)}
        >
          <dl className="dl-kv">
            <dt>Outcome</dt>
            <dd>
              <Badge tone={selected.outcome === "success" ? "ok" : "crit"}>
                {selected.outcome}
              </Badge>
            </dd>
            <dt>Audit ID</dt>
            <dd className="mono">{selected.id}</dd>
            <dt>Correlation ID</dt>
            <dd className="mono">{selected.correlation_id}</dd>
            <dt>Actor User ID</dt>
            <dd className="mono">{selected.actor_user_id ?? "system / anonymous"}</dd>
            <dt>Payload Hash</dt>
            <dd className="mono">{selected.payload_hash ?? "—"}</dd>
          </dl>
          <div className="panel" style={{ background: "var(--surface)" }}>
            <h3 className="panel-title" style={{ marginBottom: 6 }}>
              Structured Metadata
            </h3>
            <pre
              className="mono"
              style={{ margin: 0, overflowX: "auto", color: "var(--text-secondary)" }}
            >
              {JSON.stringify(selected.metadata, null, 2)}
            </pre>
          </div>
        </DetailDrawer>
      )}
    </div>
  );
}
