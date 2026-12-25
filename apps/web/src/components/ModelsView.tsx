"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  createPrediction,
  fetchPredictions,
  type InvestigationRow,
  type ModelRow,
  type PredictionRow,
  type UsageRow,
} from "@/lib/api";
import { AgentOperationsView } from "./AgentOperationsView";
import { Badge, EmptyState, severityTone } from "./Primitives";
import { StockoutRiskPanel } from "./StockoutRiskPanel";

function PredictionsPanel({
  canWrite,
  onError,
}: {
  canWrite: boolean;
  onError: (message: string | null) => void;
}) {
  const [predictions, setPredictions] = useState<PredictionRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [entityId, setEntityId] = useState("SUP-TW-001");
  const [leadTime, setLeadTime] = useState("30");
  const [onTimeRate, setOnTimeRate] = useState("0.80");
  const [activeDisruption, setActiveDisruption] = useState(true);

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      setPredictions(await fetchPredictions());
      onError(null);
    } catch (err) {
      onError(err instanceof Error ? err.message : "Failed to load predictions");
    } finally {
      setLoading(false);
    }
  }, [onError]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  async function handleCreate(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    try {
      await createPrediction({
        entity_type: "supplier",
        entity_id: entityId.trim(),
        lead_time_days: Number(leadTime),
        on_time_rate: Number(onTimeRate),
        active_disruption: activeDisruption,
        horizon_days: 14,
      });
      await refresh();
    } catch (err) {
      onError(
        err instanceof Error
          ? err.message
          : "Prediction failed (a promoted synthetic model version is required).",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="panel" style={{ marginTop: 16 }}>
      <div className="panel-header">
        <span className="panel-title">Supplier Delay Risk Predictions (Separate Model)</span>
        <span className="panel-sub">
          <Badge tone="warn">synthetic_validation_only</Badge> supplier late-delivery model output —
          not stockout risk
        </span>
      </div>
      {canWrite && (
        <form
          onSubmit={(e) => void handleCreate(e)}
          style={{ display: "flex", gap: 12, flexWrap: "wrap", alignItems: "flex-end" }}
        >
          <div className="field" style={{ minWidth: 180 }}>
            <label htmlFor="pred-entity">Entity ID</label>
            <input
              id="pred-entity"
              required
              value={entityId}
              onChange={(e) => setEntityId(e.target.value)}
            />
          </div>
          <div className="field" style={{ width: 140 }}>
            <label htmlFor="pred-lead">Lead time (days)</label>
            <input
              id="pred-lead"
              required
              type="number"
              min={0}
              max={365}
              value={leadTime}
              onChange={(e) => setLeadTime(e.target.value)}
            />
          </div>
          <div className="field" style={{ width: 140 }}>
            <label htmlFor="pred-ontime">On-time rate (0–1)</label>
            <input
              id="pred-ontime"
              required
              type="number"
              min={0}
              max={1}
              step={0.01}
              value={onTimeRate}
              onChange={(e) => setOnTimeRate(e.target.value)}
            />
          </div>
          <label style={{ display: "flex", gap: 6, alignItems: "center", marginBottom: 14 }}>
            <input
              type="checkbox"
              checked={activeDisruption}
              onChange={(e) => setActiveDisruption(e.target.checked)}
            />
            Active disruption
          </label>
          <button type="submit" className="btn btn-sm" disabled={busy} style={{ marginBottom: 10 }}>
            {busy ? "Predicting…" : "Create prediction"}
          </button>
        </form>
      )}
      {loading ? (
        <p role="status">Loading predictions…</p>
      ) : predictions.length === 0 ? (
        <EmptyState
          title="No predictions stored"
          description="Run the synthetic baseline, promote a model version (owner), then create a prediction. All inference is labelled synthetic_validation_only."
        />
      ) : (
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Entity</th>
                <th>Model</th>
                <th className="num">Probability</th>
                <th>Risk</th>
                <th className="num">Horizon</th>
                <th>Scope</th>
                <th>Created</th>
              </tr>
            </thead>
            <tbody>
              {predictions.map((p) => (
                <tr key={p.id}>
                  <td className="mono">
                    {p.entity_type}:{p.entity_id}
                  </td>
                  <td>
                    {p.model_name} {p.model_version}
                  </td>
                  <td className="num">{String(p.predicted_probability)}</td>
                  <td>
                    <Badge tone={severityTone(p.risk_category)}>{p.risk_category}</Badge>
                  </td>
                  <td className="num">{p.horizon_days}d</td>
                  <td className="mono">{p.validation_scope}</td>
                  <td className="mono">{new Date(p.created_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

export function ModelsView({
  investigations,
  usage,
  models,
  canWrite,
  canAdmin,
  canPromote,
  onRefresh,
  onError,
}: {
  investigations: InvestigationRow[];
  usage: UsageRow[];
  models: ModelRow[];
  canWrite: boolean;
  canAdmin: boolean;
  canPromote: boolean;
  onRefresh: () => Promise<void>;
  onError: (message: string | null) => void;
}) {
  return (
    <div>
      <AgentOperationsView
        investigations={investigations}
        usage={usage}
        models={models}
        canAdmin={canAdmin}
        canPromote={canPromote}
        onRefresh={async () => {
          await onRefresh();
        }}
        onError={onError}
      />
      <StockoutRiskPanel canWrite={canWrite} onError={onError} />
      <PredictionsPanel canWrite={canWrite} onError={onError} />
    </div>
  );
}
