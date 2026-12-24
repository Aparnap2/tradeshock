"use client";

import { useState, type FormEvent } from "react";
import { runScenario, type InvestigationRow, type ScenarioRow } from "@/lib/api";
import { Badge, EmptyState, formatUsd } from "./Primitives";

interface ComparisonEntry {
  scenario_name: string;
  disruption_days: number;
  total_po_exposure: string | null;
  total_revenue_at_risk: string | null;
  total_disruption_cost: string | null;
  stockout_skus: number;
}

export function ScenarioIntelligenceView({
  scenarios,
  investigations,
  canWrite,
  onRefresh,
  onError,
}: {
  scenarios: ScenarioRow[];
  investigations: InvestigationRow[];
  canWrite: boolean;
  onRefresh: () => Promise<void>;
  onError: (msg: string) => void;
}) {
  const [name, setName] = useState("Q1 Supplier Outage Sensitivity");
  const [bestDays, setBestDays] = useState(10);
  const [baseDays, setBaseDays] = useState(30);
  const [worstDays, setWorstDays] = useState(60);
  const [running, setRunning] = useState(false);

  async function handleRun(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setRunning(true);
    try {
      await runScenario({
        investigation_id: investigations[0]?.id ?? null,
        name,
        best_days: bestDays,
        base_days: baseDays,
        worst_days: worstDays,
        expedite_premium_rate: 0.2,
        alt_sourcing_premium_rate: 0.15,
      });
      await onRefresh();
    } catch (err) {
      onError(err instanceof Error ? err.message : "Scenario calculation failed.");
    } finally {
      setRunning(false);
    }
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <section className="panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">Deterministic Scenario Intelligence</h2>
            <p className="panel-sub">
              100% Python <span className="mono">Decimal</span> calculations — LLMs never compute
              authoritative financials
            </p>
          </div>
          <Badge tone="info">impact_v1.0.0</Badge>
        </div>

        {canWrite && (
          <form
            onSubmit={(e) => void handleRun(e)}
            style={{
              display: "grid",
              gridTemplateColumns: "2fr repeat(3, 1fr) auto",
              gap: 10,
              alignItems: "end",
              padding: 12,
              background: "var(--bg-elevated)",
              borderRadius: "var(--radius-sm)",
              border: "1px solid var(--border)",
            }}
          >
            <div className="field" style={{ marginBottom: 0 }}>
              <label htmlFor="sc-name">Scenario Name</label>
              <input id="sc-name" value={name} onChange={(e) => setName(e.target.value)} required />
            </div>
            <div className="field" style={{ marginBottom: 0 }}>
              <label htmlFor="sc-best">Best (d)</label>
              <input
                id="sc-best"
                type="number"
                min={1}
                max={365}
                value={bestDays}
                onChange={(e) => setBestDays(Number(e.target.value))}
              />
            </div>
            <div className="field" style={{ marginBottom: 0 }}>
              <label htmlFor="sc-base">Base (d)</label>
              <input
                id="sc-base"
                type="number"
                min={1}
                max={365}
                value={baseDays}
                onChange={(e) => setBaseDays(Number(e.target.value))}
              />
            </div>
            <div className="field" style={{ marginBottom: 0 }}>
              <label htmlFor="sc-worst">Worst (d)</label>
              <input
                id="sc-worst"
                type="number"
                min={1}
                max={365}
                value={worstDays}
                onChange={(e) => setWorstDays(Number(e.target.value))}
              />
            </div>
            <button type="submit" className="btn" disabled={running}>
              {running ? "Running…" : "Run Comparison"}
            </button>
          </form>
        )}
      </section>

      {scenarios.length === 0 ? (
        <EmptyState
          title="No persisted scenario runs"
          description="Run an investigation or click Run Comparison above to compute best/base/worst disruption impact snapshots."
        />
      ) : (
        scenarios.map((sc) => {
          const rawComps = sc.outputs_snapshot.comparisons;
          const comps = Array.isArray(rawComps) ? (rawComps as ComparisonEntry[]) : [];
          const maxCost = Math.max(1, ...comps.map((c) => Number(c.total_disruption_cost ?? 0)));
          const totalBase =
            typeof sc.outputs_snapshot.total_estimated_disruption_cost === "string"
              ? sc.outputs_snapshot.total_estimated_disruption_cost
              : null;

          return (
            <section key={sc.id} className="panel">
              <div className="panel-header">
                <div>
                  <h3 className="panel-title">{sc.name}</h3>
                  <p className="panel-sub mono">
                    formula {sc.formula_version} · run{" "}
                    {new Date(sc.created_at).toISOString().slice(0, 19).replace("T", " ")}Z
                  </p>
                </div>
                {sc.missing_inputs.length > 0 && (
                  <Badge tone="warn">missing: {sc.missing_inputs.join(", ")}</Badge>
                )}
              </div>

              {comps.length > 0 ? (
                <div className="table-wrap">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Scenario</th>
                        <th>Duration</th>
                        <th>PO Exposure</th>
                        <th>Revenue at Risk</th>
                        <th>Estimated Cost</th>
                        <th>Relative Impact</th>
                        <th>Stockout SKUs</th>
                      </tr>
                    </thead>
                    <tbody>
                      {comps.map((c) => {
                        const costNum = Number(c.total_disruption_cost ?? 0);
                        const pct = Math.min(100, Math.round((costNum / maxCost) * 100));
                        return (
                          <tr key={c.scenario_name}>
                            <td>
                              <Badge
                                tone={
                                  c.scenario_name === "worst"
                                    ? "crit"
                                    : c.scenario_name === "base"
                                      ? "warn"
                                      : "ok"
                                }
                              >
                                {c.scenario_name}
                              </Badge>
                            </td>
                            <td className="num">{c.disruption_days}d</td>
                            <td className="num">{formatUsd(c.total_po_exposure)}</td>
                            <td className="num">{formatUsd(c.total_revenue_at_risk)}</td>
                            <td className="num">{formatUsd(c.total_disruption_cost)}</td>
                            <td style={{ minWidth: 140 }}>
                              <div className="bar-track">
                                <div
                                  className={`bar-fill ${
                                    c.scenario_name === "worst"
                                      ? "crit"
                                      : c.scenario_name === "base"
                                        ? "warn"
                                        : "ok"
                                  }`}
                                  style={{ width: `${pct}%` }}
                                />
                              </div>
                            </td>
                            <td className="num">{c.stockout_skus}</td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              ) : (
                <dl className="dl-kv">
                  <dt>Total Estimated Cost</dt>
                  <dd className="num">{formatUsd(totalBase)}</dd>
                  <dt>Disruption Horizon</dt>
                  <dd className="num">{String(sc.inputs_snapshot.disruption_days ?? "—")} days</dd>
                </dl>
              )}
            </section>
          );
        })
      )}
    </div>
  );
}
