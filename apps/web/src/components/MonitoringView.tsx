"use client";

import { useCallback, useEffect, useState } from "react";
import {
  acknowledgeAlert,
  evaluateMonitoring,
  fetchMonitoringAlerts,
  fetchMonitoringNotifications,
  fetchMonitoringRules,
  resolveAlert,
  type MonitoringAlertRow,
  type MonitoringNotificationRow,
  type MonitoringRuleRow,
} from "@/lib/api";
import { Badge, EmptyState, severityTone } from "./Primitives";

export function MonitoringView({
  canWrite,
  onError,
}: {
  canWrite: boolean;
  onError: (message: string | null) => void;
}) {
  const [rules, setRules] = useState<MonitoringRuleRow[]>([]);
  const [alerts, setAlerts] = useState<MonitoringAlertRow[]>([]);
  const [notifications, setNotifications] = useState<MonitoringNotificationRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [lastEval, setLastEval] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const [r, a, n] = await Promise.all([
        fetchMonitoringRules(),
        fetchMonitoringAlerts(),
        fetchMonitoringNotifications(),
      ]);
      setRules(r);
      setAlerts(a);
      setNotifications(n);
      onError(null);
    } catch (err) {
      onError(err instanceof Error ? err.message : "Failed to load monitoring data");
    } finally {
      setLoading(false);
    }
  }, [onError]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  async function handleEvaluate() {
    setBusy(true);
    try {
      const result = await evaluateMonitoring();
      setLastEval(
        `Evaluated ${result.evaluated_rules} rules · ${result.triggered_alerts} triggered · ${result.suppressed_duplicates} suppressed (dedup/cooldown)`,
      );
      await refresh();
    } catch (err) {
      onError(err instanceof Error ? err.message : "Monitoring evaluation failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleAck(alertId: string) {
    setBusy(true);
    try {
      await acknowledgeAlert(alertId);
      await refresh();
    } catch (err) {
      onError(err instanceof Error ? err.message : "Acknowledge failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleResolve(alertId: string) {
    setBusy(true);
    try {
      await resolveAlert(alertId);
      await refresh();
    } catch (err) {
      onError(err instanceof Error ? err.message : "Resolve failed");
    } finally {
      setBusy(false);
    }
  }

  if (loading) {
    return (
      <div className="panel" role="status">
        <p style={{ margin: 0, color: "var(--muted)" }}>Loading monitoring rules and alerts…</p>
      </div>
    );
  }

  return (
    <div style={{ display: "grid", gap: 16 }}>
      <section className="panel">
        <div className="panel-header">
          <span className="panel-title">Proactive Monitoring</span>
          <span className="panel-sub">
            deterministic rules · dedup + cooldown · in-app notifications
          </span>
          {canWrite && (
            <button
              type="button"
              className="btn btn-sm"
              disabled={busy}
              onClick={() => void handleEvaluate()}
            >
              {busy ? "Evaluating…" : "Evaluate now"}
            </button>
          )}
        </div>
        {lastEval && (
          <p className="banner banner-ok" role="status">
            {lastEval}
          </p>
        )}
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Rule</th>
                <th>Type</th>
                <th>Severity</th>
                <th className="num">Threshold</th>
                <th className="num">Cooldown</th>
                <th>Enabled</th>
                <th>Last triggered</th>
              </tr>
            </thead>
            <tbody>
              {rules.map((rule) => (
                <tr key={rule.id}>
                  <td>{rule.name}</td>
                  <td className="mono">{rule.rule_type}</td>
                  <td>
                    <Badge tone={severityTone(rule.severity)}>{rule.severity}</Badge>
                  </td>
                  <td className="num">{rule.threshold === null ? "—" : String(rule.threshold)}</td>
                  <td className="num">{rule.cooldown_seconds}s</td>
                  <td>{rule.enabled ? "yes" : "no"}</td>
                  <td className="mono">
                    {rule.last_triggered_at
                      ? new Date(rule.last_triggered_at).toLocaleString()
                      : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel">
        <div className="panel-header">
          <span className="panel-title">Alerts</span>
          <span className="panel-sub">{alerts.length} total</span>
        </div>
        {alerts.length === 0 ? (
          <EmptyState
            title="No alerts triggered"
            description="Rules evaluate on event ingest, connector sync, reassessment, and manual evaluation. Threshold breaches create deduplicated alerts."
          />
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Alert</th>
                  <th>Rule</th>
                  <th>Severity</th>
                  <th>Status</th>
                  <th>Triggered</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {alerts.map((alert) => (
                  <tr key={alert.id}>
                    <td>
                      {alert.title}
                      <div style={{ color: "var(--muted)", fontSize: 12 }}>{alert.message}</div>
                    </td>
                    <td>{alert.rule_name}</td>
                    <td>
                      <Badge tone={severityTone(alert.severity)}>{alert.severity}</Badge>
                    </td>
                    <td>
                      <Badge tone={severityTone(alert.status)}>{alert.status}</Badge>
                    </td>
                    <td className="mono">{new Date(alert.triggered_at).toLocaleString()}</td>
                    <td>
                      {canWrite && alert.status === "open" && (
                        <button
                          type="button"
                          className="btn btn-ghost btn-sm"
                          disabled={busy}
                          onClick={() => void handleAck(alert.id)}
                        >
                          Acknowledge
                        </button>
                      )}{" "}
                      {canWrite && alert.status !== "resolved" && alert.status !== "dismissed" && (
                        <button
                          type="button"
                          className="btn btn-ghost btn-sm"
                          disabled={busy}
                          onClick={() => void handleResolve(alert.id)}
                        >
                          Resolve
                        </button>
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
          <span className="panel-title">Notifications</span>
          <span className="panel-sub">in-app delivered · email recorded when unconfigured</span>
        </div>
        {notifications.length === 0 ? (
          <p style={{ margin: 0, color: "var(--muted)" }}>No notifications delivered yet.</p>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Channel</th>
                  <th>Status</th>
                  <th>Created</th>
                  <th>Error</th>
                </tr>
              </thead>
              <tbody>
                {notifications.map((n) => (
                  <tr key={n.id}>
                    <td>{n.channel}</td>
                    <td>
                      <Badge tone={severityTone(n.status)}>{n.status}</Badge>
                    </td>
                    <td className="mono">{new Date(n.created_at).toLocaleString()}</td>
                    <td>{n.error ?? "—"}</td>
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
