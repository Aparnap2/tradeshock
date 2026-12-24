"use client";

import { useState, type FormEvent } from "react";
import { importSuppliers, type ImportBatchRow, type WorkspaceSnapshot } from "@/lib/api";
import { Badge, EmptyState, formatUsd, severityTone } from "./Primitives";

type NetworkSubTab = "suppliers" | "skus" | "pos" | "inventory" | "shipments" | "import";

export function SupplyNetworkView({
  data,
  searchQuery,
  canWrite,
  submitting,
  onSeedDemo,
  onRefresh,
  onError,
}: {
  data: WorkspaceSnapshot;
  searchQuery: string;
  canWrite: boolean;
  submitting: boolean;
  onSeedDemo: () => void;
  onRefresh: () => Promise<void>;
  onError: (msg: string) => void;
}) {
  const [subTab, setSubTab] = useState<NetworkSubTab>("suppliers");
  const [format, setFormat] = useState<"csv" | "json">("csv");
  const [payload, setPayload] = useState(
    "name,country_code,external_code,criticality\nNordic Sensors AB,SE,SUP-SE-101,high",
  );
  const [lastBatch, setLastBatch] = useState<ImportBatchRow | null>(null);

  const q = searchQuery.trim().toLowerCase();
  const suppliers = data.suppliers.filter(
    (s) =>
      !q || s.name.toLowerCase().includes(q) || (s.country_code ?? "").toLowerCase().includes(q),
  );
  const skuMap = new Map(data.skus.map((k) => [k.id, k.sku_code]));
  const supMap = new Map(data.suppliers.map((s) => [s.id, s.name]));

  async function handleImport(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    try {
      const batch = await importSuppliers({
        format,
        payload,
        source_name: `ui-${format}-import`,
        is_synthetic: true,
      });
      setLastBatch(batch);
      await onRefresh();
    } catch (err) {
      onError(err instanceof Error ? err.message : "Supplier import failed.");
    }
  }

  return (
    <div className="panel">
      <div className="panel-header">
        <div>
          <h2 className="panel-title">Supply Network &amp; Data Quality</h2>
          <p className="panel-sub">
            Canonical PostgreSQL business context with explicit missingness &amp; dedup flags
          </p>
        </div>
        {canWrite && (
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            disabled={submitting}
            onClick={onSeedDemo}
          >
            Seed Synthetic Dataset
          </button>
        )}
      </div>

      <div className="chip-row" style={{ marginBottom: 14 }}>
        {(
          [
            ["suppliers", `Suppliers (${data.suppliers.length})`],
            ["skus", `SKUs (${data.skus.length})`],
            ["pos", `Purchase Orders (${data.purchaseOrders.length})`],
            ["inventory", `Inventory (${data.inventory.length})`],
            ["shipments", `Shipments (${data.shipments.length})`],
            ["import", "Import CSV / JSON"],
          ] as const
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            className={`chip ${subTab === key ? "active" : ""}`}
            onClick={() => setSubTab(key)}
          >
            {label}
          </button>
        ))}
      </div>

      {subTab === "suppliers" &&
        (suppliers.length === 0 ? (
          <EmptyState
            title="No suppliers found"
            description="Import CSV/JSON records or load the synthetic scenario to populate supplier exposure links."
          />
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Supplier</th>
                  <th>Country</th>
                  <th>Criticality / Substitutability</th>
                  <th>Data Quality</th>
                  <th>Lead Time</th>
                  <th>Flags</th>
                </tr>
              </thead>
              <tbody>
                {suppliers.map((s) => {
                  const pct = Math.round(Number(s.data_quality_score) * 100);
                  return (
                    <tr key={s.id}>
                      <td>
                        <strong>{s.name}</strong>
                        <div className="mono" style={{ color: "var(--muted)" }}>
                          {s.external_code ?? "no external code"}
                        </div>
                      </td>
                      <td className="mono">{s.country_code ?? "MISSING"}</td>
                      <td>
                        <div style={{ display: "flex", gap: 4, flexWrap: "wrap" }}>
                          <Badge tone={severityTone(s.criticality)}>{s.criticality}</Badge>
                          <Badge tone="neutral">{s.substitutability}</Badge>
                        </div>
                      </td>
                      <td style={{ minWidth: 120 }}>
                        <div className="num" style={{ fontSize: 11.5, marginBottom: 3 }}>
                          {pct}%
                        </div>
                        <div className="bar-track">
                          <div
                            className={`bar-fill ${pct >= 80 ? "ok" : pct >= 50 ? "warn" : "crit"}`}
                            style={{ width: `${Math.min(100, pct)}%` }}
                          />
                        </div>
                      </td>
                      <td className="num">
                        {s.avg_lead_time_days !== null ? `${s.avg_lead_time_days}d` : "—"}
                      </td>
                      <td>
                        <div style={{ display: "flex", gap: 4, flexWrap: "wrap" }}>
                          {s.is_synthetic && <Badge tone="warn">synthetic</Badge>}
                          {s.duplicate_of_supplier_id && <Badge tone="crit">duplicate</Badge>}
                          {s.missing_fields.length > 0 && (
                            <Badge tone="warn">missing: {s.missing_fields.join(",")}</Badge>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ))}

      {subTab === "skus" &&
        (data.skus.length === 0 ? (
          <EmptyState
            title="No SKUs"
            description="Seed the synthetic dataset or create SKUs via API."
          />
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>SKU</th>
                  <th>Product</th>
                  <th>Category</th>
                  <th>Unit Cost</th>
                  <th>Selling Price</th>
                  <th>Quality</th>
                </tr>
              </thead>
              <tbody>
                {data.skus.map((k) => (
                  <tr key={k.id}>
                    <td className="mono">{k.sku_code}</td>
                    <td>{k.product_name}</td>
                    <td>{k.category ?? "—"}</td>
                    <td className="num">{formatUsd(k.unit_cost)}</td>
                    <td className="num">{formatUsd(k.selling_price)}</td>
                    <td className="num">{Math.round(Number(k.data_quality_score) * 100)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}

      {subTab === "pos" &&
        (data.purchaseOrders.length === 0 ? (
          <EmptyState title="No purchase orders" description="No open PO commitments recorded." />
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>PO #</th>
                  <th>Supplier</th>
                  <th>SKU</th>
                  <th>Qty</th>
                  <th>Total Value</th>
                  <th>ETA</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {data.purchaseOrders.map((p) => (
                  <tr key={p.id}>
                    <td className="mono">{p.po_number}</td>
                    <td>{supMap.get(p.supplier_id) ?? p.supplier_id.slice(0, 8)}</td>
                    <td className="mono">{skuMap.get(p.sku_id) ?? p.sku_id.slice(0, 8)}</td>
                    <td className="num">{p.quantity ?? "—"}</td>
                    <td className="num">{formatUsd(p.total_value)}</td>
                    <td className="mono">{p.expected_delivery_date ?? "MISSING"}</td>
                    <td>
                      <Badge tone={severityTone(p.status)}>{p.status}</Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}

      {subTab === "inventory" &&
        (data.inventory.length === 0 ? (
          <EmptyState title="No inventory positions" description="No inventory records loaded." />
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>SKU</th>
                  <th>Location</th>
                  <th>Available</th>
                  <th>Avg Daily Demand</th>
                  <th>Safety Stock</th>
                </tr>
              </thead>
              <tbody>
                {data.inventory.map((i) => (
                  <tr key={i.id}>
                    <td className="mono">{skuMap.get(i.sku_id) ?? i.sku_id.slice(0, 8)}</td>
                    <td className="mono">{i.location}</td>
                    <td className="num">{i.available_qty ?? "MISSING"}</td>
                    <td className="num">{i.avg_daily_demand ?? "MISSING"}</td>
                    <td className="num">
                      {i.safety_stock_days !== null ? `${i.safety_stock_days}d` : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}

      {subTab === "shipments" &&
        (data.shipments.length === 0 ? (
          <EmptyState title="No shipments" description="No active shipments recorded." />
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Reference</th>
                  <th>Carrier</th>
                  <th>Route</th>
                  <th>ETA</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {data.shipments.map((sh) => (
                  <tr key={sh.id}>
                    <td className="mono">{sh.shipment_ref}</td>
                    <td>{sh.carrier ?? "—"}</td>
                    <td className="mono">
                      {sh.origin_port ?? "?"} → {sh.dest_port ?? "?"}
                    </td>
                    <td className="mono">{sh.eta_date ?? "MISSING"}</td>
                    <td>
                      <Badge tone={severityTone(sh.status)}>{sh.status}</Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}

      {subTab === "import" && (
        <form onSubmit={(e) => void handleImport(e)}>
          <div className="field" style={{ maxWidth: 160 }}>
            <label htmlFor="imp-fmt">Format</label>
            <select
              id="imp-fmt"
              value={format}
              onChange={(e) => setFormat(e.target.value as "csv" | "json")}
            >
              <option value="csv">CSV</option>
              <option value="json">JSON</option>
            </select>
          </div>
          <div className="field">
            <label htmlFor="imp-payload">
              Supplier Payload (formula-injection neutralized, max 1000 rows)
            </label>
            <textarea
              id="imp-payload"
              rows={5}
              className="mono"
              value={payload}
              onChange={(e) => setPayload(e.target.value)}
            />
          </div>
          <button type="submit" className="btn btn-sm" disabled={!canWrite}>
            Run Validated Import (synthetic)
          </button>
          {lastBatch && (
            <div className="banner banner-ok" style={{ marginTop: 12 }}>
              <span>
                Imported <strong>{lastBatch.accepted_rows}</strong>/{lastBatch.total_rows} rows ·{" "}
                {lastBatch.duplicate_rows} duplicates flagged · {lastBatch.error_rows} errors · avg
                quality {lastBatch.data_quality_score}
              </span>
            </div>
          )}
        </form>
      )}
    </div>
  );
}
