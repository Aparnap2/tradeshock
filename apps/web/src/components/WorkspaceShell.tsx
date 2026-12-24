"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  ApiClientError,
  approveAction,
  executeDryRunAction,
  fetchActions,
  fetchAudit,
  fetchCurrentUser,
  fetchEvents,
  fetchInvestigations,
  fetchModels,
  fetchReadiness,
  fetchRecommendations,
  fetchScenarios,
  fetchSuppliers,
  ingestSampleEvent,
  loginWithPassword,
  logoutSession,
  runInvestigation,
  seedSyntheticDemo,
  type ActionRow,
  type AuditRow,
  type EventRow,
  type HealthResponse,
  type InvestigationRow,
  type ModelRow,
  type RecommendationRow,
  type ScenarioRow,
  type SupplierRow,
  type UserResponse,
} from "@/lib/api";

type LoadState = "loading" | "ready" | "error";
type TabKey =
  | "overview"
  | "suppliers"
  | "events"
  | "investigations"
  | "scenarios"
  | "actions"
  | "models"
  | "audit";

const TABS: readonly { key: TabKey; label: string }[] = [
  { key: "overview", label: "Overview" },
  { key: "suppliers", label: "Suppliers" },
  { key: "events", label: "Events" },
  { key: "investigations", label: "Investigations" },
  { key: "scenarios", label: "Scenarios" },
  { key: "actions", label: "Actions" },
  { key: "models", label: "Models" },
  { key: "audit", label: "Audit" },
];

export function WorkspaceShell() {
  const [healthState, setHealthState] = useState<LoadState>("loading");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);

  const [user, setUser] = useState<UserResponse | null>(null);
  const [authLoading, setAuthLoading] = useState<boolean>(true);
  const [authError, setAuthError] = useState<string | null>(null);
  const [email, setEmail] = useState<string>("");
  const [password, setPassword] = useState<string>("");
  const [submitting, setSubmitting] = useState<boolean>(false);

  const [activeTab, setActiveTab] = useState<TabKey>("overview");
  const [workspaceError, setWorkspaceError] = useState<string | null>(null);
  const [suppliers, setSuppliers] = useState<SupplierRow[]>([]);
  const [events, setEvents] = useState<EventRow[]>([]);
  const [investigations, setInvestigations] = useState<InvestigationRow[]>([]);
  const [scenarios, setScenarios] = useState<ScenarioRow[]>([]);
  const [recommendations, setRecommendations] = useState<RecommendationRow[]>([]);
  const [actions, setActions] = useState<ActionRow[]>([]);
  const [models, setModels] = useState<ModelRow[]>([]);
  const [auditRows, setAuditRows] = useState<AuditRow[]>([]);

  const refreshStatus = useCallback(async () => {
    setHealthState("loading");
    setHealthError(null);
    try {
      const data = await fetchReadiness();
      setHealth(data);
      setHealthState(data.status === "ok" ? "ready" : "error");
    } catch (err) {
      setHealth(null);
      setHealthState("error");
      setHealthError(err instanceof Error ? err.message : "Backend API unreachable");
    }
  }, []);

  const refreshWorkspace = useCallback(async () => {
    setWorkspaceError(null);
    try {
      const [sup, ev, inv, sc, rec, act, mod, aud] = await Promise.all([
        fetchSuppliers(),
        fetchEvents(),
        fetchInvestigations(),
        fetchScenarios(),
        fetchRecommendations(),
        fetchActions(),
        fetchModels(),
        fetchAudit(),
      ]);
      setSuppliers(sup);
      setEvents(ev);
      setInvestigations(inv);
      setScenarios(sc);
      setRecommendations(rec);
      setActions(act);
      setModels(mod);
      setAuditRows(aud);
    } catch (err) {
      setWorkspaceError(err instanceof Error ? err.message : "Failed to load workspace data");
    }
  }, []);

  useEffect(() => {
    let active = true;
    async function init() {
      await refreshStatus();
      try {
        const current = await fetchCurrentUser();
        if (active) {
          setUser(current);
          if (current) {
            await refreshWorkspace();
          }
        }
      } catch {
        if (active) {
          setUser(null);
        }
      } finally {
        if (active) {
          setAuthLoading(false);
        }
      }
    }
    void init();
    return () => {
      active = false;
    };
  }, [refreshStatus, refreshWorkspace]);

  async function handleSignIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setAuthError(null);
    setSubmitting(true);
    try {
      const session = await loginWithPassword(email, password);
      setUser(session.user);
      setPassword("");
      await refreshWorkspace();
    } catch (err) {
      if (err instanceof ApiClientError) {
        setAuthError(err.message);
      } else {
        setAuthError("Unable to reach authentication service.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSignOut() {
    setSubmitting(true);
    setAuthError(null);
    try {
      await logoutSession();
      setUser(null);
      setSuppliers([]);
      setEvents([]);
      setInvestigations([]);
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : "Sign-out failed.");
    } finally {
      setSubmitting(false);
    }
  }

  async function runAction(fn: () => Promise<unknown>) {
    setSubmitting(true);
    setWorkspaceError(null);
    try {
      await fn();
      await refreshWorkspace();
    } catch (err) {
      setWorkspaceError(err instanceof Error ? err.message : "Operation failed");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="shell">
      <header className="header">
        <div className="brand">
          <h1>TradeShock</h1>
          <p>Proactive supply-chain disruption decision intelligence</p>
        </div>
        <button
          type="button"
          className="btn btn-secondary"
          onClick={() => {
            void refreshStatus();
            if (user) {
              void refreshWorkspace();
            }
          }}
        >
          Refresh status
        </button>
      </header>

      <div className="grid">
        <section className="card" aria-labelledby="health-heading">
          <h2 id="health-heading">API Readiness</h2>
          {healthState === "loading" && (
            <p className="muted" role="status">
              Checking live backend readiness…
            </p>
          )}
          {healthState === "ready" && health !== null && (
            <>
              <p>
                <span className="badge badge-ok">Ready</span>
              </p>
              <dl className="dl">
                <dt>Service</dt>
                <dd>{health.service}</dd>
                <dt>Environment</dt>
                <dd>{health.environment}</dd>
                {health.components.map((comp) => (
                  <div key={comp.name} style={{ display: "contents" }}>
                    <dt>{comp.name}</dt>
                    <dd>
                      {comp.status}
                      {typeof comp.latency_ms === "number" ? ` (${comp.latency_ms} ms)` : ""}
                    </dd>
                  </div>
                ))}
              </dl>
            </>
          )}
          {healthState === "error" && (
            <>
              <p>
                <span className="badge badge-err">Unavailable</span>
              </p>
              <p className="alert alert-err" role="alert">
                {healthError ??
                  (health
                    ? `Service reported status '${health.status}'.`
                    : "Backend readiness check failed.")}
              </p>
              <p className="muted">
                No fabricated status or demo metrics are displayed when the backend is unavailable.
              </p>
            </>
          )}
        </section>

        <section className="card" aria-labelledby="session-heading">
          <h2 id="session-heading">Tenant Session</h2>
          {authLoading ? (
            <p className="muted" role="status">
              Checking session…
            </p>
          ) : user !== null ? (
            <div>
              <p>
                <span className="badge badge-ok">Signed in</span>
              </p>
              <dl className="dl" style={{ marginBottom: "1rem" }}>
                <dt>Email</dt>
                <dd>{user.email}</dd>
                <dt>Tenant</dt>
                <dd>{user.tenant_name}</dd>
                <dt>Role</dt>
                <dd>{user.role}</dd>
              </dl>
              {authError && (
                <p className="alert alert-err" role="alert">
                  {authError}
                </p>
              )}
              <button
                type="button"
                className="btn btn-secondary"
                disabled={submitting}
                onClick={() => void handleSignOut()}
              >
                Sign out
              </button>
            </div>
          ) : (
            <form onSubmit={(e) => void handleSignIn(e)} noValidate>
              {authError && (
                <p className="alert alert-err" role="alert">
                  {authError}
                </p>
              )}
              <div className="field">
                <label htmlFor="email">Email</label>
                <input
                  id="email"
                  name="email"
                  type="email"
                  autoComplete="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                />
              </div>
              <div className="field">
                <label htmlFor="password">Password</label>
                <input
                  id="password"
                  name="password"
                  type="password"
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
              </div>
              <button type="submit" className="btn" disabled={submitting}>
                {submitting ? "Signing in…" : "Sign in"}
              </button>
            </form>
          )}
        </section>
      </div>

      {user !== null && (
        <section className="card" style={{ marginTop: "1rem" }} aria-label="Operational Workspace">
          <nav
            role="tablist"
            style={{ display: "flex", flexWrap: "wrap", gap: "0.5rem", marginBottom: "1rem" }}
          >
            {TABS.map((tab) => (
              <button
                key={tab.key}
                type="button"
                role="tab"
                aria-selected={activeTab === tab.key}
                className={activeTab === tab.key ? "btn" : "btn btn-secondary"}
                onClick={() => setActiveTab(tab.key)}
              >
                {tab.label}
              </button>
            ))}
          </nav>

          {workspaceError && (
            <p className="alert alert-err" role="alert">
              {workspaceError}
            </p>
          )}

          {activeTab === "overview" && (
            <div>
              <h2>Command Center (Live Persisted Counts)</h2>
              <dl className="dl" style={{ marginBottom: "1rem" }}>
                <dt>Suppliers</dt>
                <dd>{suppliers.length}</dd>
                <dt>Events</dt>
                <dd>{events.length}</dd>
                <dt>Investigations</dt>
                <dd>{investigations.length}</dd>
                <dt>Recommendations</dt>
                <dd>{recommendations.length}</dd>
                <dt>Actions</dt>
                <dd>{actions.length}</dd>
              </dl>
              <div style={{ display: "flex", flexWrap: "wrap", gap: "0.5rem" }}>
                <button
                  type="button"
                  className="btn btn-secondary"
                  disabled={submitting}
                  onClick={() => void runAction(seedSyntheticDemo)}
                >
                  Seed synthetic dataset
                </button>
                <button
                  type="button"
                  className="btn btn-secondary"
                  disabled={submitting}
                  onClick={() => void runAction(ingestSampleEvent)}
                >
                  Ingest synthetic event
                </button>
              </div>
            </div>
          )}

          {activeTab === "suppliers" && (
            <div>
              <h2>Suppliers</h2>
              {suppliers.length === 0 ? (
                <p className="muted">No suppliers imported yet.</p>
              ) : (
                <ul>
                  {suppliers.map((s) => (
                    <li key={s.id}>
                      <strong>{s.name}</strong> ({s.country_code ?? "missing"}) · {s.criticality} ·
                      quality {s.data_quality_score}
                      {s.is_synthetic ? " [synthetic]" : ""}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {activeTab === "events" && (
            <div>
              <h2>External Events</h2>
              {events.length === 0 ? (
                <p className="muted">No events ingested yet.</p>
              ) : (
                <ul>
                  {events.map((ev) => (
                    <li key={ev.id} style={{ marginBottom: "0.5rem" }}>
                      <strong>{ev.title}</strong> [{ev.category} / {ev.severity}]
                      {ev.prompt_injection_suspected ? " ⚠ injection flagged" : ""}{" "}
                      <button
                        type="button"
                        className="btn btn-secondary"
                        disabled={submitting}
                        onClick={() => void runAction(() => runInvestigation(ev.id))}
                      >
                        Investigate
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {activeTab === "investigations" && (
            <div>
              <h2>Investigations & Evidence</h2>
              {investigations.length === 0 ? (
                <p className="muted">No investigations run yet.</p>
              ) : (
                <ul>
                  {investigations.map((inv) => (
                    <li key={inv.id}>
                      <strong>{inv.status}</strong> (confidence {inv.confidence},{" "}
                      {inv.evidence.length} evidence items
                      {inv.has_conflicts ? ", conflicts preserved" : ""}): {inv.summary}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {activeTab === "scenarios" && (
            <div>
              <h2>Deterministic Scenarios</h2>
              {scenarios.length === 0 ? (
                <p className="muted">No scenario runs recorded yet.</p>
              ) : (
                <ul>
                  {scenarios.map((sc) => (
                    <li key={sc.id}>
                      <strong>{sc.name}</strong> ({sc.formula_version})
                      {sc.missing_inputs.length > 0
                        ? ` · missing: ${sc.missing_inputs.join(", ")}`
                        : ""}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {activeTab === "actions" && (
            <div>
              <h2>Recommendations & Controlled Actions</h2>
              {actions.length === 0 ? (
                <p className="muted">No action requests queued yet.</p>
              ) : (
                <ul>
                  {actions.map((act) => (
                    <li key={act.id} style={{ marginBottom: "0.5rem" }}>
                      <strong>{act.action_type}</strong> · approval: {act.approval_status} · exec:{" "}
                      {act.execution_status} · verified: {act.verification_status}{" "}
                      {act.approval_status === "pending" && (
                        <button
                          type="button"
                          className="btn btn-secondary"
                          disabled={submitting}
                          onClick={() => void runAction(() => approveAction(act.id))}
                        >
                          Approve
                        </button>
                      )}
                      {act.approval_status === "approved" &&
                        act.execution_status !== "executed" && (
                          <button
                            type="button"
                            className="btn"
                            disabled={submitting}
                            onClick={() => void runAction(() => executeDryRunAction(act.id))}
                          >
                            Execute dry-run
                          </button>
                        )}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {activeTab === "models" && (
            <div>
              <h2>ML Model Registry</h2>
              {models.length === 0 ? (
                <p className="muted">No candidate models registered yet.</p>
              ) : (
                <ul>
                  {models.map((m) => (
                    <li key={m.id}>
                      <strong>
                        {m.model_name}:{m.version}
                      </strong>{" "}
                      [{m.status}] — {m.validation_scope}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {activeTab === "audit" && (
            <div>
              <h2>Audit Trail</h2>
              {auditRows.length === 0 ? (
                <p className="muted">No audit events recorded yet.</p>
              ) : (
                <ul>
                  {auditRows.slice(0, 20).map((a) => (
                    <li key={a.id}>
                      {a.event_type} ({a.outcome}) · {a.correlation_id}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </section>
      )}
    </main>
  );
}
