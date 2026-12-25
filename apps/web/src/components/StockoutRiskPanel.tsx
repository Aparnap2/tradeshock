"use client";

import { useState, type FormEvent } from "react";
import { createStockoutPrediction, type StockoutPredictionRow } from "@/lib/api";
import { Badge, severityTone } from "./Primitives";

type DisruptionSeverity = "none" | "low" | "medium" | "high" | "critical";

interface StockoutFormState {
  skuId: string;
  availableQty: string;
  avgDailyDemand: string;
  openPoQty: string;
  nextPoExpectedDate: string;
  safetyStockDays: string;
  reorderPoint: string;
  supplierLeadTimeDays: string;
  supplierOnTimeRate: string;
  supplierDelayCount: string;
  supplierShipmentCount: string;
  supplierConcentration: string;
  referenceDate: string;
  activeDisruption: boolean;
  disruptionSeverity: DisruptionSeverity;
  substitutable: "unknown" | "yes" | "no";
}

const INITIAL_FORM: StockoutFormState = {
  skuId: "SKU-DEMO-001",
  availableQty: "120",
  avgDailyDemand: "10",
  openPoQty: "100",
  nextPoExpectedDate: "",
  safetyStockDays: "7",
  reorderPoint: "70",
  supplierLeadTimeDays: "21",
  supplierOnTimeRate: "0.85",
  supplierDelayCount: "2",
  supplierShipmentCount: "20",
  supplierConcentration: "0.7",
  referenceDate: "",
  activeDisruption: false,
  disruptionSeverity: "none",
  substitutable: "unknown",
};

function optionalNumber(value: string): number | null {
  const trimmed = value.trim();
  if (!trimmed) return null;
  const parsed = Number(trimmed);
  return Number.isFinite(parsed) ? parsed : null;
}

function optionalText(value: string): string | null {
  const trimmed = value.trim();
  return trimmed.length > 0 ? trimmed : null;
}

function HorizonsGrid({ result }: { result: StockoutPredictionRow }) {
  const horizons = [
    {
      key: "7d",
      label: "7-day",
      probability: result.horizon_7d_probability,
      risk: result.horizon_7d_risk,
    },
    {
      key: "14d",
      label: "14-day",
      probability: result.horizon_14d_probability,
      risk: result.horizon_14d_risk,
    },
    {
      key: "30d",
      label: "30-day",
      probability: result.horizon_30d_probability,
      risk: result.horizon_30d_risk,
    },
  ];
  return (
    <div className="kpi-grid" style={{ marginTop: 12 }}>
      {horizons.map((horizon) => (
        <div key={horizon.key} className="kpi-card">
          <span className="kpi-label">{horizon.label} stockout risk</span>
          <span className="kpi-value">{(horizon.probability * 100).toFixed(1)}%</span>
          <span className="kpi-meta">
            <Badge tone={severityTone(horizon.risk)}>{horizon.risk}</Badge> ·{" "}
            {horizon.probability.toFixed(4)}
          </span>
        </div>
      ))}
    </div>
  );
}

function FeatureContributions({ result }: { result: StockoutPredictionRow }) {
  const rows =
    result.feature_contributions["30d"] ??
    result.feature_contributions["14d"] ??
    result.feature_contributions["7d"] ??
    [];
  const byHorizon = new Map<string, Map<string, number>>();
  for (const [key, entries] of Object.entries(result.feature_contributions)) {
    byHorizon.set(key, new Map(entries.map((entry) => [entry.feature, entry.contribution])));
  }
  if (rows.length === 0) return null;
  return (
    <div style={{ marginTop: 14 }}>
      <h3 className="panel-title" style={{ fontSize: 13, marginBottom: 6 }}>
        Feature Contributions (signed additive, logit scale)
      </h3>
      <div className="table-wrap">
        <table className="data-table">
          <thead>
            <tr>
              <th>Feature</th>
              <th className="num">Value</th>
              <th className="num">7d</th>
              <th className="num">14d</th>
              <th className="num">30d</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((entry) => (
              <tr key={entry.feature}>
                <td className="mono">{entry.feature}</td>
                <td className="num">{entry.value === null ? "missing" : entry.value.toFixed(4)}</td>
                <td className="num">{(byHorizon.get("7d")?.get(entry.feature) ?? 0).toFixed(4)}</td>
                <td className="num">
                  {(byHorizon.get("14d")?.get(entry.feature) ?? 0).toFixed(4)}
                </td>
                <td className="num">
                  {(byHorizon.get("30d")?.get(entry.feature) ?? 0).toFixed(4)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function StockoutRiskPanel({
  canWrite,
  onError,
}: {
  canWrite: boolean;
  onError: (message: string | null) => void;
}) {
  const [form, setForm] = useState<StockoutFormState>(INITIAL_FORM);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<StockoutPredictionRow | null>(null);

  function update<K extends keyof StockoutFormState>(key: K, value: StockoutFormState[K]) {
    setForm((previous) => ({ ...previous, [key]: value }));
  }

  async function handleSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    try {
      const prediction = await createStockoutPrediction({
        sku_id: optionalText(form.skuId),
        available_qty: optionalNumber(form.availableQty),
        avg_daily_demand: optionalNumber(form.avgDailyDemand),
        open_po_qty: optionalNumber(form.openPoQty),
        next_po_expected_date: optionalText(form.nextPoExpectedDate),
        safety_stock_days: optionalNumber(form.safetyStockDays),
        reorder_point: optionalNumber(form.reorderPoint),
        supplier_lead_time_days: optionalNumber(form.supplierLeadTimeDays),
        supplier_on_time_rate: optionalNumber(form.supplierOnTimeRate),
        supplier_delay_count: optionalNumber(form.supplierDelayCount),
        supplier_shipment_count: optionalNumber(form.supplierShipmentCount),
        supplier_concentration: optionalNumber(form.supplierConcentration),
        active_disruption: form.activeDisruption,
        disruption_severity: form.disruptionSeverity,
        supplier_substitutable:
          form.substitutable === "unknown" ? null : form.substitutable === "yes",
        reference_date: optionalText(form.referenceDate),
      });
      setResult(prediction);
      onError(null);
    } catch (err) {
      setResult(null);
      onError(err instanceof Error ? err.message : "Stockout prediction failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="panel" style={{ marginTop: 16 }}>
      <div className="panel-header">
        <div>
          <h2 className="panel-title">7/14/30-Day SKU Stockout Risk</h2>
          <p className="panel-sub">
            Uses the tenant&apos;s promoted stockout model when available; otherwise returns the
            labelled deterministic coverage-rule fallback. Missing inputs are reported, never
            defaulted.
          </p>
        </div>
        <Badge tone="warn">synthetic_validation_only</Badge>
      </div>

      {canWrite ? (
        <form onSubmit={(e) => void handleSubmit(e)}>
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(165px, 1fr))",
              gap: 12,
            }}
          >
            <div className="field">
              <label htmlFor="stockout-sku">SKU ID</label>
              <input
                id="stockout-sku"
                value={form.skuId}
                onChange={(e) => update("skuId", e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="stockout-available">Available qty</label>
              <input
                id="stockout-available"
                type="number"
                min={0}
                step="any"
                value={form.availableQty}
                onChange={(e) => update("availableQty", e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="stockout-demand">Avg daily demand</label>
              <input
                id="stockout-demand"
                type="number"
                min={0}
                step="any"
                value={form.avgDailyDemand}
                onChange={(e) => update("avgDailyDemand", e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="stockout-po-qty">Open PO qty</label>
              <input
                id="stockout-po-qty"
                type="number"
                min={0}
                step="any"
                value={form.openPoQty}
                onChange={(e) => update("openPoQty", e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="stockout-po-date">Next PO expected date</label>
              <input
                id="stockout-po-date"
                type="date"
                value={form.nextPoExpectedDate}
                onChange={(e) => update("nextPoExpectedDate", e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="stockout-safety">Safety stock days</label>
              <input
                id="stockout-safety"
                type="number"
                min={0}
                step="any"
                value={form.safetyStockDays}
                onChange={(e) => update("safetyStockDays", e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="stockout-reorder">Reorder point</label>
              <input
                id="stockout-reorder"
                type="number"
                min={0}
                step="any"
                value={form.reorderPoint}
                onChange={(e) => update("reorderPoint", e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="stockout-lead">Supplier lead time (days)</label>
              <input
                id="stockout-lead"
                type="number"
                min={0}
                max={365}
                step="any"
                value={form.supplierLeadTimeDays}
                onChange={(e) => update("supplierLeadTimeDays", e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="stockout-ontime">Supplier on-time rate (0–1)</label>
              <input
                id="stockout-ontime"
                type="number"
                min={0}
                max={1}
                step="0.01"
                value={form.supplierOnTimeRate}
                onChange={(e) => update("supplierOnTimeRate", e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="stockout-delays">Delay count</label>
              <input
                id="stockout-delays"
                type="number"
                min={0}
                step={1}
                value={form.supplierDelayCount}
                onChange={(e) => update("supplierDelayCount", e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="stockout-shipments">Shipment count</label>
              <input
                id="stockout-shipments"
                type="number"
                min={0}
                step={1}
                value={form.supplierShipmentCount}
                onChange={(e) => update("supplierShipmentCount", e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="stockout-concentration">Supplier concentration (0–1)</label>
              <input
                id="stockout-concentration"
                type="number"
                min={0}
                max={1}
                step="0.01"
                value={form.supplierConcentration}
                onChange={(e) => update("supplierConcentration", e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="stockout-reference">Reference date (optional)</label>
              <input
                id="stockout-reference"
                type="date"
                value={form.referenceDate}
                onChange={(e) => update("referenceDate", e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="stockout-severity">Disruption severity</label>
              <select
                id="stockout-severity"
                value={form.disruptionSeverity}
                onChange={(e) => update("disruptionSeverity", e.target.value as DisruptionSeverity)}
              >
                <option value="none">none</option>
                <option value="low">low</option>
                <option value="medium">medium</option>
                <option value="high">high</option>
                <option value="critical">critical</option>
              </select>
            </div>
            <div className="field">
              <label htmlFor="stockout-substitutable">Alternative supplier qualified</label>
              <select
                id="stockout-substitutable"
                value={form.substitutable}
                onChange={(e) =>
                  update("substitutable", e.target.value as StockoutFormState["substitutable"])
                }
              >
                <option value="unknown">unknown</option>
                <option value="yes">yes</option>
                <option value="no">no</option>
              </select>
            </div>
          </div>
          <div
            style={{
              display: "flex",
              gap: 16,
              alignItems: "flex-end",
              flexWrap: "wrap",
              marginTop: 12,
            }}
          >
            <label style={{ display: "flex", gap: 6, alignItems: "center" }}>
              <input
                type="checkbox"
                checked={form.activeDisruption}
                onChange={(e) => update("activeDisruption", e.target.checked)}
              />
              Active disruption affecting SKU
            </label>
            <button type="submit" className="btn btn-sm" disabled={busy}>
              {busy ? "Predicting…" : "Predict stockout risk"}
            </button>
          </div>
        </form>
      ) : (
        <p className="panel-sub">Read-only role: stockout prediction form is disabled.</p>
      )}

      {result && (
        <div style={{ marginTop: 16 }}>
          <div className="panel-header" style={{ marginBottom: 0 }}>
            <div>
              <h3 className="panel-title" style={{ fontSize: 14 }}>
                {result.sku_id ? `SKU ${result.sku_id}` : "Unidentified SKU"}
              </h3>
              <p className="panel-sub">
                {result.model_name}:{result.model_version} · mode {result.prediction_mode} ·
                confidence {result.confidence} · data quality {result.data_quality_score.toFixed(2)}
              </p>
            </div>
            <Badge tone="warn">{result.validation_scope}</Badge>
          </div>
          <HorizonsGrid result={result} />
          {result.missing_inputs.length > 0 && (
            <p className="panel-sub" role="note" style={{ marginTop: 10 }}>
              <strong>Missing inputs:</strong> {result.missing_inputs.join(", ")}
            </p>
          )}
          {result.limitations.length > 0 && (
            <ul className="panel-sub" style={{ marginTop: 10, paddingLeft: 18 }}>
              {result.limitations.map((limitation) => (
                <li key={limitation}>{limitation}</li>
              ))}
            </ul>
          )}
          <FeatureContributions result={result} />
        </div>
      )}
    </section>
  );
}
