"use client";

import { useCallback, useEffect, useState, type FormEvent, type ReactNode } from "react";
import {
  ApiClientError,
  fetchCurrentUser,
  fetchReadiness,
  fetchWorkspaceSnapshot,
  ingestSampleEvent,
  loginWithPassword,
  logoutSession,
  registerTenant,
  runInvestigation,
  seedSyntheticDemo,
  type HealthResponse,
  type UserResponse,
  type WorkspaceSnapshot,
} from "@/lib/api";
import { AgentOperationsView } from "./AgentOperationsView";
import { AuditGovernanceView } from "./AuditGovernanceView";
import { CommandCenterView, type NavKey } from "./CommandCenterView";
import { DecisionsApprovalsView } from "./DecisionsApprovalsView";
import {
  IconAudit,
  IconChevron,
  IconCommand,
  IconCpu,
  IconInvestigation,
  IconLogOut,
  IconMenu,
  IconNetwork,
  IconRadar,
  IconRefresh,
  IconScenario,
  IconSearch,
  IconShield,
} from "./Icons";
import { IntelligenceFeedView } from "./IntelligenceFeedView";
import { InvestigationWorkspaceView } from "./InvestigationWorkspaceView";
import { Badge, LifecycleRail } from "./Primitives";
import { ScenarioIntelligenceView } from "./ScenarioIntelligenceView";
import { SupplyNetworkView } from "./SupplyNetworkView";

const EMPTY_SNAPSHOT: WorkspaceSnapshot = {
  suppliers: [],
  sites: [],
  skus: [],
  purchaseOrders: [],
  inventory: [],
  shipments: [],
  events: [],
  investigations: [],
  scenarios: [],
  recommendations: [],
  actions: [],
  models: [],
  audit: [],
  usage: [],
};

const NAV_ITEMS: readonly { key: NavKey; label: string; icon: ReactNode }[] = [
  { key: "command", label: "Command Center", icon: <IconCommand /> },
  { key: "intelligence", label: "Intelligence Feed", icon: <IconRadar /> },
  { key: "investigations", label: "Investigations", icon: <IconInvestigation /> },
  { key: "network", label: "Supply Network", icon: <IconNetwork /> },
  { key: "scenarios", label: "Scenarios", icon: <IconScenario /> },
  { key: "decisions", label: "Decisions & Approvals", icon: <IconShield /> },
  { key: "agents", label: "Agent Operations", icon: <IconCpu /> },
  { key: "audit", label: "Audit & Governance", icon: <IconAudit /> },
];

export function WorkspaceShell() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthState, setHealthState] = useState<"loading" | "ready" | "error">("loading");
  const [healthError, setHealthError] = useState<string | null>(null);

  const [user, setUser] = useState<UserResponse | null>(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [authMode, setAuthMode] = useState<"signin" | "register">("signin");
  const [authError, setAuthError] = useState<string | null>(null);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [tenantName, setTenantName] = useState("");
  const [tenantSlug, setTenantSlug] = useState("");
  const [displayName, setDisplayName] = useState("");

  const [activeNav, setActiveNav] = useState<NavKey>("command");
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [workspaceError, setWorkspaceError] = useState<string | null>(null);
  const [snapshot, setSnapshot] = useState<WorkspaceSnapshot>(EMPTY_SNAPSHOT);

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

  const refreshWorkspace = useCallback(async (role: UserResponse["role"]) => {
    setWorkspaceError(null);
    try {
      const data = await fetchWorkspaceSnapshot(role);
      setSnapshot(data);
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
            await refreshWorkspace(current.role);
          }
        }
      } catch {
        if (active) setUser(null);
      } finally {
        if (active) setAuthLoading(false);
      }
    }
    void init();
    return () => {
      active = false;
    };
  }, [refreshStatus, refreshWorkspace]);

  async function handleAuthSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setAuthError(null);
    setSubmitting(true);
    try {
      const session =
        authMode === "signin"
          ? await loginWithPassword(email, password)
          : await registerTenant({
              tenant_name: tenantName,
              tenant_slug: tenantSlug,
              email,
              display_name: displayName,
              password,
            });
      setUser(session.user);
      setPassword("");
      await refreshWorkspace(session.user.role);
    } catch (err) {
      setAuthError(
        err instanceof ApiClientError ? err.message : "Unable to reach authentication service.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSignOut() {
    setSubmitting(true);
    try {
      await logoutSession();
      setUser(null);
      setSnapshot(EMPTY_SNAPSHOT);
      setActiveNav("command");
    } catch (err) {
      setWorkspaceError(err instanceof Error ? err.message : "Sign-out failed.");
    } finally {
      setSubmitting(false);
    }
  }

  async function runAndRefresh(fn: () => Promise<unknown>, nextTab?: NavKey) {
    if (!user) return;
    setSubmitting(true);
    setWorkspaceError(null);
    try {
      await fn();
      await refreshWorkspace(user.role);
      if (nextTab) setActiveNav(nextTab);
    } catch (err) {
      setWorkspaceError(err instanceof Error ? err.message : "Operation failed.");
    } finally {
      setSubmitting(false);
    }
  }

  if (authLoading) {
    return (
      <main className="auth-page">
        <p style={{ color: "var(--muted)" }} role="status">
          Initializing TradeShock Control Tower…
        </p>
      </main>
    );
  }

  if (!user) {
    return (
      <main className="auth-page">
        <div className="auth-grid">
          <section className="auth-hero">
            <div>
              <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 18 }}>
                <span className="brand-glyph">TS</span>
                <div>
                  <h1 style={{ margin: 0, fontSize: 18, letterSpacing: "-0.02em" }}>TradeShock</h1>
                  <p style={{ margin: 0, fontSize: 12, color: "var(--muted)" }}>
                    Supply Chain Intelligence &amp; Response Platform
                  </p>
                </div>
              </div>
              <h2 style={{ margin: "0 0 10px", fontSize: 22, letterSpacing: "-0.02em" }}>
                From external signals to verified business action.
              </h2>
              <p style={{ margin: "0 0 18px", color: "var(--text-secondary)", fontSize: 13.5 }}>
                Tenant-isolated disruption monitoring, deterministic financial impact, bounded
                LangGraph investigations, and payload-bound human approvals.
              </p>
              <LifecycleRail activeIndex={0} />
            </div>

            <div className="panel panel-tight" style={{ background: "var(--surface)" }}>
              <div className="panel-header" style={{ marginBottom: 6 }}>
                <span className="panel-title">Live Backend Readiness</span>
                {healthState === "ready" && <Badge tone="ok">Ready</Badge>}
                {healthState === "loading" && <Badge tone="info">Checking…</Badge>}
                {healthState === "error" && <Badge tone="crit">Unavailable</Badge>}
              </div>
              {healthState === "ready" && health ? (
                <dl className="dl-kv">
                  <dt>Service</dt>
                  <dd className="mono">{health.service}</dd>
                  <dt>Environment</dt>
                  <dd className="mono">{health.environment}</dd>
                  {health.components.map((c) => (
                    <div key={c.name} style={{ display: "contents" }}>
                      <dt>{c.name}</dt>
                      <dd className="mono">
                        {c.status}
                        {typeof c.latency_ms === "number" ? ` (${c.latency_ms} ms)` : ""}
                      </dd>
                    </div>
                  ))}
                </dl>
              ) : healthState === "error" ? (
                <p style={{ margin: 0, fontSize: 12, color: "var(--crit)" }} role="alert">
                  {healthError ?? "Backend readiness check failed."} No fabricated metrics are
                  shown.
                </p>
              ) : (
                <p style={{ margin: 0, fontSize: 12, color: "var(--muted)" }}>
                  Contacting API health endpoint…
                </p>
              )}
            </div>
          </section>

          <section className="auth-card">
            <div className="chip-row" style={{ marginBottom: 16 }}>
              <button
                type="button"
                className={`chip ${authMode === "signin" ? "active" : ""}`}
                onClick={() => {
                  setAuthMode("signin");
                  setAuthError(null);
                }}
              >
                Sign in
              </button>
              <button
                type="button"
                className={`chip ${authMode === "register" ? "active" : ""}`}
                onClick={() => {
                  setAuthMode("register");
                  setAuthError(null);
                }}
              >
                Create tenant
              </button>
            </div>

            <form onSubmit={(e) => void handleAuthSubmit(e)} noValidate>
              {authError && (
                <p className="banner banner-err" style={{ marginBottom: 12 }} role="alert">
                  {authError}
                </p>
              )}
              {authMode === "register" && (
                <>
                  <div className="field">
                    <label htmlFor="tenant-name">Organization Name</label>
                    <input
                      id="tenant-name"
                      required
                      value={tenantName}
                      onChange={(e) => {
                        setTenantName(e.target.value);
                        if (!tenantSlug) {
                          setTenantSlug(
                            e.target.value
                              .toLowerCase()
                              .replace(/[^a-z0-9]+/g, "-")
                              .replace(/^-|-$/g, ""),
                          );
                        }
                      }}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="tenant-slug">Workspace Slug</label>
                    <input
                      id="tenant-slug"
                      required
                      className="mono"
                      value={tenantSlug}
                      onChange={(e) => setTenantSlug(e.target.value)}
                    />
                  </div>
                  <div className="field">
                    <label htmlFor="display-name">Display Name</label>
                    <input
                      id="display-name"
                      required
                      value={displayName}
                      onChange={(e) => setDisplayName(e.target.value)}
                    />
                  </div>
                </>
              )}
              <div className="field">
                <label htmlFor="email">Work Email</label>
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
                  autoComplete={authMode === "signin" ? "current-password" : "new-password"}
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
              </div>
              <button
                type="submit"
                className="btn"
                style={{ width: "100%", marginTop: 6 }}
                disabled={submitting}
              >
                {submitting
                  ? "Authenticating…"
                  : authMode === "signin"
                    ? "Sign in"
                    : "Create isolated tenant"}
              </button>
            </form>
          </section>
        </div>
      </main>
    );
  }

  const canWrite = user.role !== "viewer";
  const canApprove = user.role === "admin" || user.role === "owner";
  const canPromote = user.role === "owner";
  const pendingCount = snapshot.actions.filter((a) => a.approval_status === "pending").length;
  const critCount = snapshot.events.filter(
    (e) => e.severity === "critical" || e.severity === "high",
  ).length;
  const activeNavMeta = NAV_ITEMS.find((n) => n.key === activeNav) ?? NAV_ITEMS[0]!;

  return (
    <div className={`app-layout ${collapsed ? "collapsed" : ""}`}>
      <aside
        className={`sidebar ${mobileOpen ? "mobile-open" : ""}`}
        aria-label="Primary navigation"
      >
        <div className="sidebar-brand">
          <div className="brand-mark">
            <span className="brand-glyph">TS</span>
            {!collapsed && (
              <div>
                <div className="brand-title">TradeShock</div>
                <div className="brand-sub">Control Tower</div>
              </div>
            )}
          </div>
          <button
            type="button"
            className="icon-btn"
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            onClick={() => setCollapsed((v) => !v)}
          >
            <IconChevron style={{ transform: collapsed ? "none" : "rotate(180deg)" }} />
          </button>
        </div>

        <nav className="nav-list">
          {NAV_ITEMS.map((item) => {
            const count =
              item.key === "intelligence"
                ? critCount
                : item.key === "decisions"
                  ? pendingCount
                  : item.key === "investigations"
                    ? snapshot.investigations.length
                    : 0;
            const tone =
              item.key === "intelligence" && critCount > 0
                ? "crit"
                : item.key === "decisions" && pendingCount > 0
                  ? "warn"
                  : "";
            return (
              <button
                key={item.key}
                type="button"
                aria-current={activeNav === item.key ? "page" : undefined}
                className={`nav-item ${activeNav === item.key ? "active" : ""}`}
                onClick={() => {
                  setActiveNav(item.key);
                  setMobileOpen(false);
                }}
              >
                {item.icon}
                {!collapsed && (
                  <>
                    <span>{item.label}</span>
                    {count > 0 && <span className={`nav-badge ${tone}`}>{count}</span>}
                  </>
                )}
              </button>
            );
          })}
        </nav>

        <div className="sidebar-footer">
          <div className="health-pill">
            <span
              className={`dot ${
                healthState === "ready"
                  ? "dot-ok"
                  : healthState === "error"
                    ? "dot-err"
                    : "dot-warn"
              }`}
            />
            {!collapsed && (
              <span>
                {healthState === "ready"
                  ? `DB healthy (${health?.components[0]?.latency_ms ?? "?"}ms)`
                  : healthState === "error"
                    ? "API / DB unavailable"
                    : "Checking health…"}
              </span>
            )}
          </div>
          {!collapsed && (
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              style={{ width: "100%" }}
              onClick={() => void handleSignOut()}
            >
              <IconLogOut />
              Sign out
            </button>
          )}
        </div>
      </aside>

      <div className="main-col">
        <header className="topbar">
          <div className="topbar-left">
            <button
              type="button"
              className="icon-btn mobile-only"
              aria-label="Toggle navigation menu"
              onClick={() => setMobileOpen((v) => !v)}
            >
              <IconMenu />
            </button>
            <div className="breadcrumb">
              <span>{user.tenant_name}</span>
              <span aria-hidden="true">/</span>
              <strong>{activeNavMeta.label}</strong>
            </div>
            <Badge tone="neutral">{health?.environment ?? "unknown"}</Badge>
          </div>
          <div className="topbar-right">
            <label className="search-box" aria-label="Search workspace">
              <IconSearch />
              <input
                type="search"
                placeholder="Filter signals, suppliers, audit…"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
              />
            </label>
            <button
              type="button"
              className="icon-btn"
              aria-label="Refresh workspace"
              onClick={() => {
                void refreshStatus();
                void refreshWorkspace(user.role);
              }}
            >
              <IconRefresh />
            </button>
            <Badge tone="info">
              {user.display_name} · {user.role}
            </Badge>
          </div>
        </header>

        <main className="content">
          {workspaceError && (
            <div className="banner banner-err" role="alert">
              <span>{workspaceError}</span>
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                onClick={() => setWorkspaceError(null)}
              >
                Dismiss
              </button>
            </div>
          )}

          {activeNav === "command" && (
            <CommandCenterView
              data={snapshot}
              health={health}
              submitting={submitting}
              canWrite={canWrite}
              onNavigate={setActiveNav}
              onSeedDemo={() => void runAndRefresh(seedSyntheticDemo)}
              onIngestSample={() => void runAndRefresh(ingestSampleEvent)}
              onInvestigate={(id) =>
                void runAndRefresh(() => runInvestigation(id), "investigations")
              }
            />
          )}

          {activeNav === "intelligence" && (
            <IntelligenceFeedView
              events={snapshot.events}
              searchQuery={searchQuery}
              canWrite={canWrite}
              submitting={submitting}
              onInvestigate={(id) =>
                void runAndRefresh(() => runInvestigation(id), "investigations")
              }
              onIngestSample={() => void runAndRefresh(ingestSampleEvent)}
              onRefresh={() => refreshWorkspace(user.role)}
              onError={setWorkspaceError}
            />
          )}

          {activeNav === "investigations" && (
            <InvestigationWorkspaceView
              investigations={snapshot.investigations}
              events={snapshot.events}
              onOpenDecisions={() => setActiveNav("decisions")}
            />
          )}

          {activeNav === "network" && (
            <SupplyNetworkView
              data={snapshot}
              searchQuery={searchQuery}
              canWrite={canWrite}
              submitting={submitting}
              onSeedDemo={() => void runAndRefresh(seedSyntheticDemo)}
              onRefresh={() => refreshWorkspace(user.role)}
              onError={setWorkspaceError}
            />
          )}

          {activeNav === "scenarios" && (
            <ScenarioIntelligenceView
              scenarios={snapshot.scenarios}
              investigations={snapshot.investigations}
              canWrite={canWrite}
              onRefresh={() => refreshWorkspace(user.role)}
              onError={setWorkspaceError}
            />
          )}

          {activeNav === "decisions" && (
            <DecisionsApprovalsView
              recommendations={snapshot.recommendations}
              actions={snapshot.actions}
              canWrite={canWrite}
              canApprove={canApprove}
              onRefresh={() => refreshWorkspace(user.role)}
              onError={setWorkspaceError}
            />
          )}

          {activeNav === "agents" && (
            <AgentOperationsView
              investigations={snapshot.investigations}
              usage={snapshot.usage}
              models={snapshot.models}
              canAdmin={canApprove}
              canPromote={canPromote}
              onRefresh={() => refreshWorkspace(user.role)}
              onError={setWorkspaceError}
            />
          )}

          {activeNav === "audit" && (
            <AuditGovernanceView
              audit={snapshot.audit}
              searchQuery={searchQuery}
              role={user.role}
            />
          )}
        </main>
      </div>
    </div>
  );
}
