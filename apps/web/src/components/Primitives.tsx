"use client";

import { useEffect, type ReactNode } from "react";
import { IconClose } from "./Icons";

export type BadgeTone = "ok" | "warn" | "crit" | "info" | "neutral";

export function Badge({ tone = "neutral", children }: { tone?: BadgeTone; children: ReactNode }) {
  return <span className={`badge badge-${tone}`}>{children}</span>;
}

export function severityTone(severity: string): BadgeTone {
  const s = severity.toLowerCase();
  if (s === "critical" || s === "high" || s === "rejected" || s === "failed") return "crit";
  if (s === "medium" || s === "pending" || s === "unreviewed" || s === "candidate") return "warn";
  if (
    s === "verified" ||
    s === "approved" ||
    s === "executed" ||
    s === "promoted" ||
    s === "low" ||
    s === "success"
  ) {
    return "ok";
  }
  return "info";
}

export function formatUsd(raw: string | number | null | undefined): string {
  if (raw === null || raw === undefined || raw === "") return "Missing data";
  const num = typeof raw === "number" ? raw : Number(raw);
  if (Number.isNaN(num)) return String(raw);
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  }).format(num);
}

const LIFECYCLE_STAGES = [
  "Signal",
  "Context",
  "Investigation",
  "Impact",
  "Decision",
  "Execution",
  "Verification",
] as const;

export function LifecycleRail({ activeIndex }: { activeIndex: number }) {
  return (
    <div className="lifecycle-rail" aria-label="TradeShock decision lifecycle">
      {LIFECYCLE_STAGES.map((stage, idx) => (
        <div key={stage} style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
          <span
            className={`lifecycle-step ${
              idx < activeIndex ? "done" : idx === activeIndex ? "active" : ""
            }`}
          >
            <span>{idx + 1}.</span>
            <span>{stage}</span>
          </span>
          {idx < LIFECYCLE_STAGES.length - 1 && (
            <span style={{ color: "var(--border-strong)", fontSize: 11 }} aria-hidden="true">
              →
            </span>
          )}
        </div>
      ))}
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <div className="empty-state">
      <h3>{title}</h3>
      <p>{description}</p>
      {action}
    </div>
  );
}

export function DetailDrawer({
  title,
  subtitle,
  onClose,
  children,
}: {
  title: string;
  subtitle?: string;
  onClose: () => void;
  children: ReactNode;
}) {
  useEffect(() => {
    function handleKey(event: KeyboardEvent) {
      if (event.key === "Escape") onClose();
    }
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [onClose]);

  return (
    <div
      className="drawer-backdrop"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label={title}
    >
      <div className="drawer-panel" onClick={(e) => e.stopPropagation()}>
        <div className="panel-header" style={{ marginBottom: 4 }}>
          <div>
            <h2 className="panel-title" style={{ fontSize: 15 }}>
              {title}
            </h2>
            {subtitle && <p className="panel-sub">{subtitle}</p>}
          </div>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Close drawer">
            <IconClose />
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}
