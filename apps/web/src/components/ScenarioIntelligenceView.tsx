"use client";

import { useState, type FormEvent } from "react";
import {
  createSandboxScenario,
  runScenario,
  type InvestigationRow,
  type ScenarioRow,
} from "@/lib/api";
import { Badge, EmptyState, formatUsd } from "./Primitives";

interface ComparisonEntry {
  scenario_name: string;
  disruption_days: number;
  total_po_exposure: string | null;
  total_revenue_at_risk: string | null;
  total_disruption_cost: string | null;
  stockout_skus: number;
}

interface SandboxSkuResult {
  sku_code: string;
  currency: string | null;
  effective_daily_demand: string | null;
  incoming_units: string | null;
  supply_units: string | null;
  coverage_days: string | null;
  stockout_days: string | null;
  unmet_units: string | null;
  lost_revenue: string | null;
  lost_margin: string | null;
  emergency_procurement_units: string | null;
  emergency_procurement_premium_cost: string | null;
  emergency_procurement_cost: string | null;
  alternative_supplier_applicable: boolean;
  alternative_stockout_days: string | null;
  alternative_supplier_cost: string | null;
  missing_inputs: string[];
  formula_version: string;
}

interface SandboxCurrencyTotals {
  currency: string;
  sku_count: number;
  total_lost_revenue: string | null;
  total_lost_margin: string | null;
  total_emergency_procurement_premium_cost: string | null;
  total_emergency_procurement_cost: string | null;
  total_alternative_supplier_cost: string | null;
}

interface SandboxAggregate {
  total_stockout_days: string | null;
  total_unmet_units: string | null;
  stockout_sku_count: number;
  currency_totals: SandboxCurrencyTotals[];
  missing_inputs: string[];
  formula_version: string;
}

interface SandboxOutputs {
  formula_version: string;
  scenario_name: string | null;
  delay_days: number;
  injected_failure_mode: string | null;
  per_sku: SandboxSkuResult[];
  aggregate: SandboxAggregate;
}

function isSandboxScenario(scenario: ScenarioRow): boolean {
  return scenario.formula_version.startsWith("procurement_sandbox");
}

function SandboxScenarioCard({ scenario }: { scenario: ScenarioRow }) {
  const outputs = scenario.outputs_snapshot as unknown as SandboxOutputs;
  return (
    <section className="panel">
      <div className="panel-header">
        <div>
          <h3 className="panel-title">{scenario.name}</h3>
          <p className="panel-sub mono">
            formula {scenario.formula_version} · delay {outputs.delay_days}d
          </p>
        </div>
        {scenario.missing_inputs.length > 0 && (
          <Badge tone="warn">missing: {scenario.missing_inputs.join(", ")}</Badge>
        )}
      </div>
      {outputs.per_sku.length > 0 ? (
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>SKU</th>
                <th className="num">Coverage (d)</th>
                <th className="num">Stockout (d)</th>
                <th className="num">Unmet units</th>
                <th className="num">Lost margin</th>
                <th className="num">Emergency cost</th>
                <th className="num">Alternative cost</th>
              </tr>
            </thead>
            <tbody>
              {outputs.per_sku.map((row) => (
                <tr key={row.sku_code}>
                  <td className="mono">{row.sku_code}</td>
                  <td className="num">{row.coverage_days ?? "—"}</td>
                  <td className="num">{row.stockout_days ?? "—"}</td>
                  <td className="num">{row.unmet_units ?? "—"}</td>
                  <td className="num">{row.lost_margin ?? "—"}</td>
                  <td className="num">{row.emergency_procurement_cost ?? "—"}</td>
                  <td className="num">{row.alternative_supplier_cost ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="panel-sub">No SKU rows (missing SKU inputs).</p>
      )}
      <dl className="dl-kv">
        <dt>Total stockout days</dt>
        <dd className="num">{outputs.aggregate.total_stockout_days ?? "—"}</dd>
        <dt>Total unmet units</dt>
        <dd className="num">{outputs.aggregate.total_unmet_units ?? "—"}</dd>
        <dt>Stockout SKUs</dt>
        <dd className="num">{outputs.aggregate.stockout_sku_count}</dd>
        {outputs.aggregate.currency_totals.length > 0 && (
          <>
            <dt>Currency totals</dt>
            <dd>{outputs.aggregate.currency_totals.map((c) => c.currency).join(", ")}</dd>
          </>
        )}
      </dl>
    </section>
  );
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

  const [sandboxDelayDays, setSandboxDelayDays] = useState(14);
  const [sandboxDemandMultiplier, setSandboxDemandMultiplier] = useState(1);
  const [sandboxAltLeadTime, setSandboxAltLeadTime] = useState("");
  const [sandboxAltQualified, setSandboxAltQualified] = useState(false);
  const [sandboxEmergencyPremium, setSandboxEmergencyPremium] = useState(0.2);
  const [sandboxAltPremium, setSandboxAltPremium] = useState(0);
  const [sandboxPartialRatio, setSandboxPartialRatio] = useState(1);
  const [sandboxRunning, setSandboxRunning] = useState(false);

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

  async function handleSandboxRun(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setSandboxRunning(true);
    try {
      await createSandboxScenario({
        name: "Procurement sandbox",
        delay_days: sandboxDelayDays,
        demand_multiplier: sandboxDemandMultiplier,
        alternative_supplier_lead_time_days: sandboxAltLeadTime.trim()
          ? Number(sandboxAltLeadTime)
          : null,
        alternative_supplier_qualified: sandboxAltQualified,
        emergency_procurement_premium_rate: sandboxEmergencyPremium,
        alternative_supplier_premium_rate: sandboxAltPremium,
        partial_fulfilment_ratio: sandboxPartialRatio,
      });
      await onRefresh();
    } catch (err) {
      onError(err instanceof Error ? err.message : "Sandbox scenario failed.");
    } finally {
      setSandboxRunning(false);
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

      <section className="panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">Procurement Sandbox</h2>
            <p className="panel-sub">
              Deterministic seeded environment with delay, demand, alternative sourcing, emergency
              procurement cost, and partial fulfilment.
            </p>
          </div>
          <Badge tone="info">procurement_sandbox_v1.0.0</Badge>
        </div>
        {canWrite && (
          <form
            onSubmit={(e) => void handleSandboxRun(e)}
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(140px, 1fr)) auto",
              gap: 10,
              alignItems: "end",
              padding: 12,
              background: "var(--bg-elevated)",
              borderRadius: "var(--radius-sm)",
              border: "1px solid var(--border)",
            }}
          >
            <div className="field" style={{ marginBottom: 0 }}>
              <label htmlFor="sb-delay">Delay (d)</label>
              <input
                id="sb-delay"
                type="number"
                min={1}
                max={365}
                value={sandboxDelayDays}
                onChange={(e) => setSandboxDelayDays(Number(e.target.value))}
              />
            </div>
            <div className="field" style={{ marginBottom: 0 }}>
              <label htmlFor="sb-demand">Demand multiplier</label>
              <input
                id="sb-demand"
                type="number"
                min={0.1}
                step="0.1"
                value={sandboxDemandMultiplier}
                onChange={(e) => setSandboxDemandMultiplier(Number(e.target.value))}
              />
            </div>
            <div className="field" style={{ marginBottom: 0 }}>
              <label htmlFor="sb-alt-lead">Alt lead time (d, optional)</label>
              <input
                id="sb-alt-lead"
                type="number"
                min={0}
                max={365}
                value={sandboxAltLeadTime}
                onChange={(e) => setSandboxAltLeadTime(e.target.value)}
              />
            </div>
            <div className="field" style={{ marginBottom: 0 }}>
              <label htmlFor="sb-alt-premium">Alt premium</label>
              <input
                id="sb-alt-premium"
                type="number"
                min={0}
                max={1}
                step="0.1"
                value={sandboxAltPremium}
                onChange={(e) => setSandboxAltPremium(Number(e.target.value))}
              />
            </div>
            <div className="field" style={{ marginBottom: 0 }}>
              <label htmlFor="sb-emergency-premium">Emergency premium</label>
              <input
                id="sb-emergency-premium"
                type="number"
                min={0}
                max={2}
                step="0.1"
                value={sandboxEmergencyPremium}
                onChange={(e) => setSandboxEmergencyPremium(Number(e.target.value))}
              />
            </div>
            <div className="field" style={{ marginBottom: 0 }}>
              <label htmlFor="sb-partial">Partial fulfilment</label>
              <input
                id="sb-partial"
                type="number"
                min={0}
                max={1}
                step="0.1"
                value={sandboxPartialRatio}
                onChange={(e) => setSandboxPartialRatio(Number(e.target.value))}
              />
            </div>
            <label style={{ display: "flex", gap: 6, alignItems: "center" }}>
              <input
                type="checkbox"
                checked={sandboxAltQualified}
                onChange={(e) => setSandboxAltQualified(e.target.checked)}
              />
              Alternative supplier qualified
            </label>
            <button type="submit" className="btn btn-sm" disabled={sandboxRunning}>
              {sandboxRunning ? "Running…" : "Run sandbox scenario"}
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
          if (isSandboxScenario(sc)) {
            return <SandboxScenarioCard key={sc.id} scenario={sc} />;
          }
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
