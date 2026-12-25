"use client";

import { useState } from "react";
import type { EventRow, InvestigationRow } from "@/lib/api";
import { Badge, EmptyState, formatUsd, severityTone } from "./Primitives";

export function InvestigationWorkspaceView({
  investigations,
  events,
  onOpenDecisions,
  onReassess,
}: {
  investigations: InvestigationRow[];
  events: EventRow[];
  onOpenDecisions: () => void;
  onReassess?: (investigationId: string) => void;
}) {
  const [selectedId, setSelectedId] = useState<string | null>(investigations[0]?.id ?? null);
  const active = investigations.find((i) => i.id === selectedId) ?? investigations[0] ?? null;

  if (investigations.length === 0) {
    return (
      <EmptyState
        title="No investigations executed yet"
        description="Open Intelligence Feed and click Investigate on an ingested disruption signal to run the bounded LangGraph workflow, collect evidence, preserve conflicts, and compute deterministic impact."
      />
    );
  }

  const eventMap = new Map(events.map((e) => [e.id, e]));
  const linkedEvent = active ? eventMap.get(active.event_id) : undefined;
  const exposure = active?.exposure_snapshot ?? {};
  const affectedSups = Array.isArray(exposure.affected_suppliers)
    ? (exposure.affected_suppliers as Array<Record<string, unknown>>)
    : [];
  const affectedPoValue =
    typeof exposure.affected_po_value === "string" || typeof exposure.affected_po_value === "number"
      ? exposure.affected_po_value
      : null;

  return (
    <div className="split-master-detail">
      <section className="panel" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        <div className="panel-header" style={{ marginBottom: 4 }}>
          <h2 className="panel-title">Investigations ({investigations.length})</h2>
        </div>
        {investigations.map((inv) => {
          const ev = eventMap.get(inv.event_id);
          return (
            <button
              key={inv.id}
              type="button"
              className={`item-row ${active?.id === inv.id ? "selected" : ""}`}
              onClick={() => setSelectedId(inv.id)}
            >
              <strong style={{ fontSize: 12.5 }}>{ev?.title ?? inv.event_id.slice(0, 8)}</strong>
              <div style={{ display: "flex", gap: 5, flexWrap: "wrap" }}>
                <Badge tone={severityTone(inv.lifecycle_phase ?? inv.status)}>
                  {inv.lifecycle_phase ?? inv.status}
                </Badge>
                <Badge tone="neutral">conf {inv.confidence}</Badge>
                {inv.has_conflicts && <Badge tone="warn">conflict</Badge>}
              </div>
              <span className="mono" style={{ color: "var(--muted)" }}>
                {inv.evidence.length} evidence · {inv.steps_executed} steps · {inv.tokens_used} tok
              </span>
            </button>
          );
        })}
      </section>

      {active && (
        <section style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          <div className="panel">
            <div className="panel-header">
              <div>
                <h2 className="panel-title" style={{ fontSize: 16 }}>
                  {linkedEvent?.title ?? "Investigation Detail"}
                </h2>
                <p className="panel-sub mono">
                  thread {active.thread_id} · created{" "}
                  {new Date(active.created_at).toISOString().slice(0, 19).replace("T", " ")}Z
                </p>
              </div>
              <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                <Badge tone={severityTone(active.lifecycle_phase ?? active.status)}>
                  phase {active.lifecycle_phase ?? active.status}
                </Badge>
                {active.has_conflicts && <Badge tone="warn">Conflicts Preserved</Badge>}
                <button type="button" className="btn btn-sm" onClick={onOpenDecisions}>
                  Review Decisions
                </button>
                {onReassess && active && (
                  <button
                    type="button"
                    className="btn btn-ghost btn-sm"
                    onClick={() => onReassess(active.id)}
                  >
                    Reassess investigation
                  </button>
                )}
              </div>
            </div>

            <div className="banner banner-warn" style={{ marginBottom: 12 }}>
              <span>
                <strong>Interpretation boundary:</strong> The summary below is produced by{" "}
                <span className="mono">{active.engine_mode ?? "MOCK_LLM"}</span> synthesis and
                strictly separated from deterministic exposure and financial records.
              </span>
            </div>

            <p style={{ margin: "0 0 12px", fontSize: 13.5, color: "var(--text)" }}>
              {active.summary}
            </p>
            <p style={{ margin: "0 0 12px" }}>
              <Badge tone="info">stage {active.stage ?? active.status}</Badge>{" "}
              <Badge tone="neutral">engine {active.engine_mode ?? "MOCK_LLM"}</Badge>{" "}
              {(active.stages_completed ?? []).map((stage) => (
                <Badge key={stage} tone="ok">
                  {stage}
                </Badge>
              ))}
              {active.resumed_from_checkpoint && <Badge tone="warn">resumed from checkpoint</Badge>}
              {active.failure_reason && <Badge tone="crit">{active.failure_reason}</Badge>}
            </p>
            {active.lifecycle_reason && (
              <p className="panel-sub" style={{ margin: "0 0 12px" }}>
                Lifecycle reason: {active.lifecycle_reason}
              </p>
            )}

            <div className="kpi-grid" style={{ gridTemplateColumns: "repeat(4, minmax(0, 1fr))" }}>
              <div className="kpi-card">
                <span className="kpi-label">Confidence</span>
                <span className="kpi-value">{active.confidence}</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">Exposed Suppliers</span>
                <span className="kpi-value">{affectedSups.length}</span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">PO Value Exposed</span>
                <span className="kpi-value" style={{ fontSize: 20 }}>
                  {formatUsd(affectedPoValue)}
                </span>
              </div>
              <div className="kpi-card">
                <span className="kpi-label">Token Budget</span>
                <span className="kpi-value" style={{ fontSize: 20 }}>
                  {active.tokens_used}/{active.budget_tokens}
                </span>
              </div>
            </div>
          </div>

          <div className="split-2">
            <section className="panel">
              <div className="panel-header">
                <h3 className="panel-title">Evidence Explorer ({active.evidence.length})</h3>
              </div>
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                {active.evidence.map((item) => (
                  <div
                    key={item.id}
                    className="item-row"
                    style={{
                      cursor: "default",
                      borderColor: item.conflicts_with_id ? "rgba(251,191,36,0.45)" : undefined,
                    }}
                  >
                    <div
                      style={{
                        display: "flex",
                        justifyContent: "space-between",
                        gap: 8,
                        flexWrap: "wrap",
                      }}
                    >
                      <span className="mono" style={{ color: "var(--accent)" }}>
                        {item.source_ref}
                      </span>
                      <div style={{ display: "flex", gap: 4 }}>
                        <Badge tone="neutral">{item.claim_type}</Badge>
                        <Badge tone="info">rel {item.reliability_score}</Badge>
                        {item.conflicts_with_id && <Badge tone="warn">conflicts</Badge>}
                      </div>
                    </div>
                    <p style={{ margin: 0, fontSize: 12.5, color: "var(--text-secondary)" }}>
                      {item.excerpt}
                    </p>
                  </div>
                ))}
              </div>
            </section>

            <section className="panel">
              <div className="panel-header">
                <h3 className="panel-title">Execution Trace</h3>
              </div>
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                {active.trace_log.map((entry, idx) => (
                  <div key={idx} className="item-row" style={{ cursor: "default" }}>
                    <span
                      className="mono"
                      style={{
                        color: "var(--ok)",
                        overflowWrap: "anywhere",
                        wordBreak: "break-word",
                      }}
                    >
                      {idx + 1}. {String(entry.step ?? "step")}
                    </span>
                    {Array.isArray(entry.rejected_claims) && entry.rejected_claims.length > 0 && (
                      <span className="mono" style={{ color: "var(--crit)" }}>
                        rejected: {entry.rejected_claims.join(", ")}
                      </span>
                    )}
                  </div>
                ))}
              </div>
            </section>
          </div>
        </section>
      )}
    </div>
  );
}
