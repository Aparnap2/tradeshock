"use client";

import { useCallback, useEffect, useState } from "react";
import {
  downloadReportCsv,
  fetchReport,
  fetchReportCatalog,
  type ReportCatalogItem,
  type ReportResponse,
} from "@/lib/api";
import { Badge, EmptyState } from "./Primitives";

function cellText(value: unknown): string {
  if (value === null || value === undefined) return "—";
  if (typeof value === "boolean") return value ? "true" : "false";
  return String(value);
}

export function ReportsView({
  canWrite,
  onError,
}: {
  canWrite: boolean;
  onError: (message: string | null) => void;
}) {
  const [catalog, setCatalog] = useState<ReportCatalogItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedKey, setSelectedKey] = useState<string>("");
  const [report, setReport] = useState<ReportResponse | null>(null);
  const [reportLoading, setReportLoading] = useState(false);
  const [downloading, setDownloading] = useState(false);

  const loadCatalog = useCallback(async () => {
    setLoading(true);
    try {
      const data = await fetchReportCatalog();
      setCatalog(data.reports);
      onError(null);
    } catch (err) {
      onError(err instanceof Error ? err.message : "Failed to load report catalog");
    } finally {
      setLoading(false);
    }
  }, [onError]);

  useEffect(() => {
    void loadCatalog();
  }, [loadCatalog]);

  useEffect(() => {
    if (!selectedKey) {
      setReport(null);
      return;
    }
    let active = true;
    setReportLoading(true);
    fetchReport(selectedKey)
      .then((data) => {
        if (active) setReport(data);
      })
      .catch((err: unknown) => {
        if (active) {
          onError(err instanceof Error ? err.message : "Failed to generate report");
        }
      })
      .finally(() => {
        if (active) setReportLoading(false);
      });
    return () => {
      active = false;
    };
  }, [selectedKey, onError]);

  async function handleDownload() {
    if (!selectedKey) return;
    setDownloading(true);
    try {
      const blob = await downloadReportCsv(selectedKey);
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `tradeshock-${selectedKey}.csv`;
      anchor.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      onError(err instanceof Error ? err.message : "CSV export failed");
    } finally {
      setDownloading(false);
    }
  }

  if (loading) {
    return (
      <div className="panel" role="status">
        <p style={{ margin: 0, color: "var(--muted)" }}>Loading report catalog…</p>
      </div>
    );
  }

  if (catalog.length === 0) {
    return (
      <EmptyState
        title="No reports available"
        description="The report catalog is empty. Check backend availability and retry."
      />
    );
  }

  const previewRows = report ? report.rows.slice(0, 50) : [];

  return (
    <div style={{ display: "grid", gap: 16 }}>
      <section className="panel">
        <div className="panel-header">
          <span className="panel-title">Reports</span>
          <span className="panel-sub">tenant-scoped · JSON preview · audited CSV export</span>
        </div>
        <div className="field" style={{ maxWidth: 520 }}>
          <label htmlFor="report-key">Report</label>
          <select
            id="report-key"
            value={selectedKey}
            onChange={(e) => setSelectedKey(e.target.value)}
          >
            <option value="">Select a report…</option>
            {catalog.map((item) => (
              <option key={item.key} value={item.key}>
                {item.title}
              </option>
            ))}
          </select>
        </div>
        {selectedKey && (
          <p style={{ margin: "8px 0 0", color: "var(--muted)" }}>
            {catalog.find((c) => c.key === selectedKey)?.description}
          </p>
        )}
        {reportLoading && (
          <p role="status" style={{ marginTop: 12 }}>
            Generating report…
          </p>
        )}
        {report && (
          <div style={{ display: "grid", gap: 12, marginTop: 12 }}>
            <p style={{ margin: 0 }}>
              <Badge tone="info">{report.data_scope}</Badge>{" "}
              <Badge tone="neutral">{report.row_count} rows</Badge>{" "}
              <Badge tone="neutral">{new Date(report.generated_at).toLocaleString()}</Badge>{" "}
              {canWrite && (
                <button
                  type="button"
                  className="btn btn-sm"
                  disabled={downloading}
                  onClick={() => void handleDownload()}
                >
                  {downloading ? "Exporting…" : "Download CSV"}
                </button>
              )}
            </p>
            {previewRows.length === 0 ? (
              <p style={{ margin: 0, color: "var(--muted)" }}>
                No rows in scope for this tenant yet.
              </p>
            ) : (
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      {report.columns.map((col) => (
                        <th key={col}>{col}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {previewRows.map((row, idx) => (
                      <tr key={idx}>
                        {report.columns.map((col) => (
                          <td key={col}>{cellText(row[col])}</td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            {report.rows.length > 50 && (
              <p style={{ margin: 0, color: "var(--muted)" }}>
                Showing first 50 of {report.row_count} rows — download CSV for the full export.
              </p>
            )}
            <ul style={{ margin: 0, color: "var(--muted)", fontSize: 12 }}>
              {report.limitations.map((lim) => (
                <li key={lim}>{lim}</li>
              ))}
            </ul>
          </div>
        )}
      </section>
    </div>
  );
}
