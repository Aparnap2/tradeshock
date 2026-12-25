"use client";

import type { HealthResponse, WorkspaceSnapshot } from "@/lib/api";
import { Badge, EmptyState, LifecycleRail, formatUsd, severityTone } from "./Primitives";

export type NavKey =
  | "command"
  | "intelligence"
  | "investigations"
  | "exposure"
  | "network"
  | "scenarios"
  | "decisions"
  | "monitoring"
  | "reports"
  | "models"
  | "agents"
  | "audit"
  | "settings";

export function CommandCenterView({
  data,
  health,
  submitting,
  canWrite,
  onNavigate,
  onSeedDemo,
  onIngestSample,
  onInvestigate,
}: {
  data: WorkspaceSnapshot;
  health: HealthResponse | null;
  submitting: boolean;
  canWrite: boolean;
  onNavigate: (tab: NavKey) => void;
  onSeedDemo: () => void;
  onIngestSample: () => void;
  onInvestigate: (eventId: string) => void;
}) {
  const criticalEvents = data.events.filter(
    (e) => e.severity === "critical" || e.severity === "high",
  );
  const pendingApprovals = data.actions.filter((a) => a.approval_status === "pending");
  const verifiedActions = data.actions.filter((a) => a.verification_status === "verified");
  const openPoTotal = data.purchaseOrders
    .filter((p) => p.status !== "received" && p.status !== "cancelled" && p.total_value !== null)
    .reduce((acc, p) => acc + Number(p.total_value ?? 0), 0);
  const hasPoCurrency = data.purchaseOrders.some((p) => p.total_value !== null);
  const syntheticOnly = data.suppliers.length > 0 && data.suppliers.every((s) => s.is_synthetic);
  const hasLiveLlm = data.investigations.some((i) => i.engine_mode === "LIVE_LLM");
  const topEvent = criticalEvents[0] ?? data.events[0] ?? null;
  const latestScenario = data.scenarios[0];
  const latestExposureCost =
    latestScenario &&
    typeof latestScenario.outputs_snapshot.total_estimated_disruption_cost === "string"
      ? latestScenario.outputs_snapshot.total_estimated_disruption_cost
      : null;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <LifecycleRail
        activeIndex={
          verifiedActions.length > 0
            ? 6
            : pendingApprovals.length > 0
              ? 4
              : data.investigations.length > 0
                ? 2
                : data.events.length > 0
                  ? 0
                  : 1
        }
      />

      <div className="banner banner-warn">
        <span>
          <strong>Qualification status:</strong> Investigation engine:{" "}
          <span className="mono">{hasLiveLlm ? "LIVE_LLM (grounded)" : "MOCK_LLM"}</span> · ML
          pipeline: <span className="mono">synthetic_validation_only</span>
          {syntheticOnly ? " · Internal supply-chain records are synthetic fixtures." : ""}
        </span>
        <Badge tone={health?.status === "ok" ? "ok" : "crit"}>
          API {health?.status === "ok" ? "Operational" : "Unavailable"}
        </Badge>
      </div>

      {topEvent && (
        <div
          className="panel"
          style={{
            background:
              "linear-gradient(120deg, rgba(14, 116, 144, 0.24) 0%, rgba(15, 23, 42, 0.96) 62%, rgba(185, 28, 28, 0.16) 100%)",
            borderColor: "rgba(56, 189, 248, 0.35)",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 16,
            flexWrap: "wrap",
          }}
        >
          <div style={{ minWidth: "min(260px, 100%)", flex: "1 1 280px" }}>
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginBottom: 6 }}>
              <Badge tone={severityTone(topEvent.severity)}>
                Priority Signal · {topEvent.severity}
              </Badge>
              {topEvent.corroboration_status === "corroborated" && (
                <Badge tone="ok">
                  corroborated · {topEvent.independent_source_count ?? 2} sources
                  {topEvent.corroboration_score ? ` · ${topEvent.corroboration_score}` : ""}
                </Badge>
              )}
              <Badge tone="info">{topEvent.category}</Badge>
              {topEvent.is_synthetic && <Badge tone="warn">synthetic</Badge>}
            </div>
            <h2
              style={{
                margin: 0,
                fontSize: 18,
                fontWeight: 700,
                letterSpacing: "-0.02em",
                overflowWrap: "anywhere",
              }}
            >
              {topEvent.title}
            </h2>
            <p style={{ margin: "4px 0 0", fontSize: 12.5, color: "var(--text-secondary)" }}>
              {topEvent.countries.join(", ") || "Global"}
              {topEvent.port_codes.length ? ` · ${topEvent.port_codes.join(", ")}` : ""} ·{" "}
              {data.investigations.length > 0
                ? `${data.investigations.length} evidence-backed investigation(s) persisted`
                : "Ready for exposure mapping and investigation"}
            </p>
          </div>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={() => onNavigate("intelligence")}
            >
              Inspect Signal
            </button>
            <button
              type="button"
              className="btn btn-sm"
              onClick={() =>
                data.investigations.length > 0
                  ? onNavigate("investigations")
                  : onInvestigate(topEvent.id)
              }
            >
              {data.investigations.length > 0 ? "View Investigation →" : "Investigate →"}
            </button>
          </div>
        </div>
      )}

      <div className="kpi-grid">
        <div className="kpi-card">
          <span className="kpi-label">High / Critical Signals</span>
          <span
            className="kpi-value"
            style={{ color: criticalEvents.length > 0 ? "var(--crit)" : undefined }}
          >
            {String(criticalEvents.length).padStart(2, "0")}
          </span>
          <span className="kpi-meta">{data.events.length} total ingested events</span>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">Active Investigations</span>
          <span
            className="kpi-value"
            style={{ color: data.investigations.length > 0 ? "var(--accent)" : undefined }}
          >
            {String(data.investigations.length).padStart(2, "0")}
          </span>
          <span className="kpi-meta">
            {data.investigations.filter((i) => i.has_conflicts).length} with preserved conflicts
          </span>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">Awaiting Approval</span>
          <span
            className="kpi-value"
            style={{ color: pendingApprovals.length > 0 ? "var(--warn)" : undefined }}
          >
            {String(pendingApprovals.length).padStart(2, "0")}
          </span>
          <span className="kpi-meta">{verifiedActions.length} executed &amp; verified</span>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">Open PO Exposure</span>
          <span className="kpi-value">{hasPoCurrency ? formatUsd(openPoTotal) : "—"}</span>
          <span className="kpi-meta">
            {latestExposureCost
              ? `Latest modeled impact: ${formatUsd(latestExposureCost)}`
              : `${data.purchaseOrders.length} purchase orders tracked`}
          </span>
        </div>
      </div>

      {data.suppliers.length === 0 && data.events.length === 0 ? (
        <EmptyState
          title="No supply-chain data or signals yet"
          description="TradeShock never displays fabricated live metrics. Import your supplier CSV/JSON in Supply Network, or load the clearly labelled synthetic disruption scenario to test the end-to-end lifecycle."
          action={
            canWrite ? (
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap", justifyContent: "center" }}>
                <button type="button" className="btn" disabled={submitting} onClick={onSeedDemo}>
                  Seed synthetic supply chain
                </button>
                <button
                  type="button"
                  className="btn btn-ghost"
                  onClick={() => onNavigate("network")}
                >
                  Import CSV / JSON
                </button>
              </div>
            ) : undefined
          }
        />
      ) : (
        <div className="split-2">
          <section className="panel">
            <div className="panel-header">
              <div>
                <h2 className="panel-title">Priority Intelligence Queue</h2>
                <p className="panel-sub">Persisted disruption signals ranked by severity</p>
              </div>
              <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                {canWrite && (
                  <button
                    type="button"
                    className="btn btn-ghost btn-sm"
                    disabled={submitting}
                    onClick={onIngestSample}
                  >
                    + Synthetic Signal
                  </button>
                )}
                <button
                  type="button"
                  className="btn btn-ghost btn-sm"
                  onClick={() => onNavigate("intelligence")}
                >
                  View all
                </button>
              </div>
            </div>
            {data.events.length === 0 ? (
              <EmptyState
                title="No external signals ingested"
                description="Ingest an external disruption signal to map exposure across your suppliers."
                action={
                  canWrite ? (
                    <button
                      type="button"
                      className="btn btn-sm"
                      disabled={submitting}
                      onClick={onIngestSample}
                    >
                      Ingest synthetic port disruption
                    </button>
                  ) : undefined
                }
              />
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                {data.events.slice(0, 5).map((ev) => (
                  <div key={ev.id} className="item-row" style={{ cursor: "default" }}>
                    <div
                      style={{
                        display: "flex",
                        justifyContent: "space-between",
                        alignItems: "center",
                        gap: 8,
                        flexWrap: "wrap",
                      }}
                    >
                      <strong style={{ fontSize: 13 }}>{ev.title}</strong>
                      <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                        <Badge tone={severityTone(ev.severity)}>{ev.severity}</Badge>
                        <Badge tone="neutral">{ev.category}</Badge>
                        {ev.is_synthetic && <Badge tone="warn">synthetic</Badge>}
                        {ev.prompt_injection_suspected && (
                          <Badge tone="crit">injection flagged</Badge>
                        )}
                      </div>
                    </div>
                    <div
                      style={{
                        display: "flex",
                        justifyContent: "space-between",
                        alignItems: "center",
                        gap: 8,
                        fontSize: 12,
                        color: "var(--muted)",
                        flexWrap: "wrap",
                      }}
                    >
                      <span>
                        {ev.countries.length > 0 ? ev.countries.join(", ") : "Region unresolved"}
                        {ev.port_codes.length > 0 ? ` · ${ev.port_codes.join(", ")}` : ""}
                        {ev.duplicate_count > 0 ? ` · ${ev.duplicate_count} dup suppressed` : ""}
                      </span>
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
                  </div>
                ))}
              </div>
            )}
          </section>

          <section className="panel">
            <div className="panel-header">
              <div>
                <h2 className="panel-title">Recent System Activity</h2>
                <p className="panel-sub">Real persisted audit records (no mock feed)</p>
              </div>
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                onClick={() => onNavigate("audit")}
              >
                Open Audit
              </button>
            </div>
            {data.audit.length === 0 ? (
              <p className="panel-sub">No audit records returned for this role/tenant.</p>
            ) : (
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Event</th>
                      <th>Outcome</th>
                      <th>Correlation</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.audit.slice(0, 7).map((row) => (
                      <tr key={row.id}>
                        <td className="mono">{row.event_type}</td>
                        <td>
                          <Badge tone={row.outcome === "success" ? "ok" : "crit"}>
                            {row.outcome}
                          </Badge>
                        </td>
                        <td className="mono" style={{ color: "var(--muted)" }}>
                          {row.correlation_id.slice(0, 8)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </div>
      )}

      <div className="panel panel-tight">
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            gap: 12,
            flexWrap: "wrap",
          }}
        >
          <span style={{ fontSize: 12.5, color: "var(--text-secondary)" }}>
            <strong>Quick actions:</strong> {data.suppliers.length} suppliers · {data.skus.length}{" "}
            SKUs · {data.shipments.length} shipments · {data.recommendations.length} ranked
            mitigations · {data.models.length} ML candidates
          </span>
          <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={() => onNavigate("decisions")}
            >
              Decisions &amp; Approvals
            </button>
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={() => onNavigate("scenarios")}
            >
              Scenario Lab
            </button>
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={() => onNavigate("agents")}
            >
              Agent Ops
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
