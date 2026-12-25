"use client";

import {
  evaluateStockoutCandidate,
  promoteMlModel,
  runSyntheticMlBaseline,
  type InvestigationRow,
  type ModelRow,
  type UsageRow,
} from "@/lib/api";
import { Badge, EmptyState, severityTone } from "./Primitives";

export function AgentOperationsView({
  investigations,
  usage,
  models,
  canAdmin,
  canPromote,
  onRefresh,
  onError,
}: {
  investigations: InvestigationRow[];
  usage: UsageRow[];
  models: ModelRow[];
  canAdmin: boolean;
  canPromote: boolean;
  onRefresh: () => Promise<void>;
  onError: (msg: string) => void;
}) {
  const totalTokens = investigations.reduce((sum, i) => sum + i.tokens_used, 0);
  const totalSteps = investigations.reduce((sum, i) => sum + i.steps_executed, 0);

  async function handleRun(fn: () => Promise<unknown>) {
    try {
      await fn();
      await onRefresh();
    } catch (err) {
      onError(err instanceof Error ? err.message : "Operation failed.");
    }
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <div className="kpi-grid">
        <div className="kpi-card">
          <span className="kpi-label">LangGraph Runs</span>
          <span className="kpi-value">{investigations.length}</span>
          <span className="kpi-meta">{totalSteps} total node steps</span>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">Recorded Tokens</span>
          <span className="kpi-value">{totalTokens}</span>
          <span className="kpi-meta">Mode: MOCK_LLM (zero spend)</span>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">Usage Telemetry Rows</span>
          <span className="kpi-value">{usage.length}</span>
          <span className="kpi-meta">External provider calls</span>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">ML Models Registered</span>
          <span className="kpi-value">{models.length}</span>
          <span className="kpi-meta">Human promotion gate active</span>
        </div>
      </div>

      <section className="panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">LangGraph Execution Telemetry</h2>
            <p className="panel-sub">
              Durable PostgresCheckpointSaver active on PostgreSQL; synthesis stays MOCK_LLM unless
              live mode is wired
            </p>
          </div>
          <Badge tone="info">LangGraph</Badge>
        </div>
        {investigations.length === 0 ? (
          <EmptyState
            title="Zero agent runs recorded"
            description="No investigation runs exist for this tenant yet. (This is zero activity, not missing telemetry.)"
          />
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Thread ID</th>
                  <th>Status</th>
                  <th>Steps</th>
                  <th>Tokens / Budget</th>
                  <th>Conflicts</th>
                </tr>
              </thead>
              <tbody>
                {investigations.map((inv) => (
                  <tr key={inv.id}>
                    <td className="mono">{inv.thread_id}</td>
                    <td>
                      <Badge tone={severityTone(inv.status)}>{inv.status}</Badge>
                    </td>
                    <td className="num">{inv.steps_executed}</td>
                    <td className="num">
                      {inv.tokens_used} / {inv.budget_tokens}
                    </td>
                    <td>
                      {inv.has_conflicts ? (
                        <Badge tone="warn">preserved</Badge>
                      ) : (
                        <Badge tone="ok">none</Badge>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">Scoped ML Model Registry</h2>
            <p className="panel-sub">
              Candidate models require explicit owner promotion and disclose validation scope
            </p>
          </div>
          {canAdmin && (
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => void handleRun(evaluateStockoutCandidate)}
              >
                Evaluate Stockout Candidate
              </button>
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => void handleRun(runSyntheticMlBaseline)}
              >
                Run Supplier Delay Baseline
              </button>
            </div>
          )}
        </div>
        {models.length === 0 ? (
          <EmptyState
            title="No ML candidates registered"
            description="Evaluate the time-aware stockout candidate or run the separate supplier-delay synthetic baseline to inspect calibration and drift metrics."
          />
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Model</th>
                  <th>Scope</th>
                  <th>Status</th>
                  <th>Algorithm</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {models.map((m) => (
                  <tr key={m.id}>
                    <td className="mono">
                      {m.model_name}:{m.version}
                    </td>
                    <td>
                      <Badge tone="warn">{m.validation_scope}</Badge>
                    </td>
                    <td>
                      <Badge tone={severityTone(m.status)}>{m.status}</Badge>
                    </td>
                    <td className="mono">{m.algorithm}</td>
                    <td>
                      {canPromote && m.status === "candidate" ? (
                        <button
                          type="button"
                          className="btn btn-sm"
                          onClick={() => void handleRun(() => promoteMlModel(m.id))}
                        >
                          Promote (Owner)
                        </button>
                      ) : (
                        <span className="panel-sub">—</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
