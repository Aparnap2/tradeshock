"use client";

import {
  createActionRequest,
  decideActionApproval,
  decideRecommendation,
  executeDryRunAction,
  type ActionRow,
  type RecommendationRow,
} from "@/lib/api";
import { Badge, EmptyState, formatUsd, severityTone } from "./Primitives";

export function DecisionsApprovalsView({
  recommendations,
  actions,
  canWrite,
  canApprove,
  onRefresh,
  onError,
}: {
  recommendations: RecommendationRow[];
  actions: ActionRow[];
  canWrite: boolean;
  canApprove: boolean;
  onRefresh: () => Promise<void>;
  onError: (msg: string) => void;
}) {
  async function wrap(fn: () => Promise<unknown>) {
    try {
      await fn();
      await onRefresh();
    } catch (err) {
      onError(err instanceof Error ? err.message : "Action failed.");
    }
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <div className="banner banner-ok">
        <span>
          <strong>Policy Engine Active (outside LLM):</strong> Payments, autonomous purchasing, and
          autonomous supplier switching are hard-blocked. Approvals bind to the exact{" "}
          <span className="mono">SHA-256</span> payload hash and expire automatically.
        </span>
      </div>

      <section className="panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">
              Ranked Mitigation Recommendations ({recommendations.length})
            </h2>
            <p className="panel-sub">Transparent scoring with trade-offs &amp; preconditions</p>
          </div>
        </div>
        {recommendations.length === 0 ? (
          <EmptyState
            title="No mitigation recommendations yet"
            description="Run an investigation on an exposed disruption signal to generate ranked options."
          />
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            {recommendations.map((rec) => {
              const scorePct = Math.min(100, Math.round(Number(rec.weighted_score) * 100));
              return (
                <div key={rec.id} className="item-row" style={{ cursor: "default" }}>
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                      gap: 10,
                      flexWrap: "wrap",
                    }}
                  >
                    <strong>{rec.title}</strong>
                    <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                      <Badge tone="info">score {rec.weighted_score}</Badge>
                      <Badge tone="neutral">{rec.time_to_effect_days}d effect</Badge>
                      <Badge tone={severityTone(rec.decision_status)}>{rec.decision_status}</Badge>
                      {rec.requires_approval && <Badge tone="warn">approval required</Badge>}
                    </div>
                  </div>
                  <div className="bar-track" style={{ maxWidth: 260 }}>
                    <div className="bar-fill" style={{ width: `${scorePct}%` }} />
                  </div>
                  <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>
                    Est. cost: <span className="num">{formatUsd(rec.estimated_cost_usd)}</span> ·
                    Trade-offs: {rec.trade_offs.join("; ")}
                  </div>
                  <div style={{ fontSize: 11.5, color: "var(--muted)" }}>
                    Preconditions: {rec.preconditions.join("; ")}
                  </div>
                  {canWrite && (
                    <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginTop: 4 }}>
                      <button
                        type="button"
                        className="btn btn-sm"
                        onClick={() =>
                          void wrap(() =>
                            createActionRequest({
                              recommendation_id: rec.id,
                              action_type: rec.action_type,
                              payload: {
                                recommendation_id: rec.id,
                                option_key: rec.option_key,
                                title: rec.title,
                              },
                              idempotency_key: `rec-${rec.id}`,
                              dry_run: true,
                            }),
                          )
                        }
                      >
                        Queue Approval Request
                      </button>
                      {rec.decision_status === "proposed" && (
                        <>
                          <button
                            type="button"
                            className="btn btn-ghost btn-sm"
                            onClick={() =>
                              void wrap(() => decideRecommendation(rec.id, "accepted"))
                            }
                          >
                            Accept
                          </button>
                          <button
                            type="button"
                            className="btn btn-danger btn-sm"
                            onClick={() =>
                              void wrap(() =>
                                decideRecommendation(
                                  rec.id,
                                  "rejected",
                                  "Dismissed during operator review",
                                ),
                              )
                            }
                          >
                            Reject
                          </button>
                        </>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </section>

      <section className="panel">
        <div className="panel-header">
          <div>
            <h2 className="panel-title">
              Approval Queue &amp; Verified Execution ({actions.length})
            </h2>
            <p className="panel-sub">Payload-bound approvals with idempotent dry-run dispatch</p>
          </div>
        </div>
        {actions.length === 0 ? (
          <EmptyState
            title="No actions queued"
            description="Queue an approval request from a recommendation above to test the governed approval → execution → verification pipeline."
          />
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Action</th>
                  <th>Payload SHA-256</th>
                  <th>Approval</th>
                  <th>Execution</th>
                  <th>Verification</th>
                  <th>Controls</th>
                </tr>
              </thead>
              <tbody>
                {actions.map((act) => (
                  <tr key={act.id}>
                    <td>
                      <strong className="mono">{act.action_type}</strong>
                      <div className="mono" style={{ color: "var(--muted)" }}>
                        {act.dry_run ? "dry-run sandbox" : "http receiver dispatch"} ·{" "}
                        {act.attempts} att
                      </div>
                      {act.dispatch?.receipt_id && (
                        <div className="mono" style={{ color: "var(--ok)", fontSize: 11 }}>
                          receipt {act.dispatch.receipt_id.slice(0, 14)}… ({act.dispatch.status})
                        </div>
                      )}
                    </td>
                    <td className="mono" style={{ color: "var(--accent)" }}>
                      {act.payload_hash.slice(0, 12)}…
                    </td>
                    <td>
                      <Badge tone={severityTone(act.approval_status)}>{act.approval_status}</Badge>
                    </td>
                    <td>
                      <Badge tone={severityTone(act.execution_status)}>
                        {act.execution_status}
                      </Badge>
                    </td>
                    <td>
                      <Badge tone={severityTone(act.verification_status)}>
                        {act.verification_status}
                      </Badge>
                    </td>
                    <td>
                      <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                        {canApprove &&
                          act.approval_status === "pending" &&
                          act.execution_status !== "executed" && (
                            <>
                              <button
                                type="button"
                                className="btn btn-sm"
                                onClick={() =>
                                  void wrap(() => decideActionApproval(act.id, "approved"))
                                }
                              >
                                Approve
                              </button>
                              <button
                                type="button"
                                className="btn btn-danger btn-sm"
                                onClick={() =>
                                  void wrap(() => decideActionApproval(act.id, "rejected"))
                                }
                              >
                                Reject
                              </button>
                            </>
                          )}
                        {canWrite &&
                          act.approval_status === "approved" &&
                          act.execution_status !== "executed" && (
                            <button
                              type="button"
                              className="btn btn-sm"
                              onClick={() => void wrap(() => executeDryRunAction(act.id))}
                            >
                              Execute Dry-Run
                            </button>
                          )}
                      </div>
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
