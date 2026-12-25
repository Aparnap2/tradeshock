import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ModelsView } from "@/components/ModelsView";

const stockoutResponse = {
  id: "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
  model_version_id: null,
  sku_id: "SKU-LOW-STOCK",
  horizon_7d_probability: 0.82,
  horizon_14d_probability: 0.88,
  horizon_30d_probability: 0.93,
  horizon_7d_risk: "high",
  horizon_14d_risk: "high",
  horizon_30d_risk: "critical",
  feature_contributions: {
    "7d": [
      { feature: "coverage_gap", contribution: 1.2, value: 0.5 },
      { feature: "disruption_severity", contribution: 0.4, value: 1.0 },
    ],
    "14d": [
      { feature: "coverage_gap", contribution: 1.4, value: 0.5 },
      { feature: "disruption_severity", contribution: 0.4, value: 1.0 },
    ],
    "30d": [
      { feature: "coverage_gap", contribution: 1.6, value: 0.5 },
      { feature: "disruption_severity", contribution: 0.4, value: 1.0 },
    ],
  },
  model_name: "coverage-rule-fallback",
  model_version: "fallback-v1",
  prediction_mode: "rule_based_fallback",
  validation_scope: "unvalidated_fallback",
  predicted_at: "2026-12-25T00:00:00Z",
  missing_inputs: ["reorder_point"],
  data_quality_score: 0.9,
  confidence: "medium",
  limitations: ["Synthetic fallback bands are unvalidated."],
};

const evaluatedModel = {
  id: "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
  model_name: "stockout-risk-logreg",
  version: "stockout-v1-abc123",
  algorithm: "logistic_regression_l2_pure_python",
  validation_scope: "synthetic_validation_only",
  dataset_version: "synthetic-stockout-v1",
  status: "candidate",
  metrics: { horizons: {} },
  limitations: ["Synthetic validation only."],
  promoted_at: null,
};

function makeFetchMock(
  predictResponse: () => Response = () =>
    new Response(JSON.stringify(stockoutResponse), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    }),
) {
  return vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === "string" ? input : input.toString();
    if (url.endsWith("/api/v1/predictions") && init?.method === "GET") {
      return new Response(JSON.stringify([]), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    }
    if (url.endsWith("/api/v1/ml/stockout/predict")) {
      return predictResponse();
    }
    if (url.endsWith("/api/v1/ml/stockout/evaluate")) {
      return new Response(JSON.stringify(evaluatedModel), {
        status: 201,
        headers: { "Content-Type": "application/json" },
      });
    }
    return new Response(JSON.stringify([]), { status: 200 });
  });
}

function renderModels(options: {
  canWrite?: boolean;
  canAdmin?: boolean;
  onRefresh?: () => Promise<void>;
}) {
  const onError = vi.fn<(message: string | null) => void>();
  const onRefresh = options.onRefresh ?? vi.fn(async () => {});
  render(
    <ModelsView
      investigations={[]}
      usage={[]}
      models={[]}
      canWrite={options.canWrite ?? true}
      canAdmin={options.canAdmin ?? true}
      canPromote={options.canAdmin ?? true}
      onRefresh={onRefresh}
      onError={onError}
    />,
  );
  return { onError, onRefresh };
}

describe("stockout model surfaces", () => {
  it("submits stockout inputs and renders horizons, explanations, and fallback labelling", async () => {
    const fetchMock = makeFetchMock();
    vi.stubGlobal("fetch", fetchMock);
    const { onError } = renderModels({});

    expect(screen.getByText("7/14/30-Day SKU Stockout Risk")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Evaluate Stockout Candidate" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run Supplier Delay Baseline" })).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("SKU ID"), { target: { value: "SKU-LOW-STOCK" } });
    fireEvent.change(screen.getByLabelText("Available qty"), { target: { value: "30" } });
    fireEvent.change(screen.getByLabelText("Avg daily demand"), { target: { value: "12" } });
    fireEvent.change(screen.getByLabelText("Next PO expected date"), {
      target: { value: "2026-12-31" },
    });
    fireEvent.change(screen.getByLabelText("Reference date (optional)"), {
      target: { value: "2026-12-25" },
    });
    fireEvent.change(screen.getByLabelText("Disruption severity"), {
      target: { value: "critical" },
    });
    fireEvent.change(screen.getByLabelText("Alternative supplier qualified"), {
      target: { value: "no" },
    });
    fireEvent.click(screen.getByLabelText("Active disruption affecting SKU"));

    fireEvent.click(screen.getByRole("button", { name: "Predict stockout risk" }));

    await waitFor(() => {
      expect(screen.getByText("82.0%")).toBeInTheDocument();
    });
    expect(screen.getByText("88.0%")).toBeInTheDocument();
    expect(screen.getByText("93.0%")).toBeInTheDocument();
    expect(screen.getByText(/coverage-rule-fallback:fallback-v1/)).toBeInTheDocument();
    expect(screen.getByText(/mode rule_based_fallback/)).toBeInTheDocument();
    expect(screen.getAllByText("unvalidated_fallback").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("synthetic_validation_only").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/Missing inputs:/)).toBeInTheDocument();
    expect(screen.getByText(/reorder_point/)).toBeInTheDocument();
    expect(screen.getByText("coverage_gap")).toBeInTheDocument();
    expect(
      screen.getByText("Feature Contributions (signed additive, logit scale)"),
    ).toBeInTheDocument();
    expect(screen.getByText("Synthetic fallback bands are unvalidated.")).toBeInTheDocument();

    const predictCall = fetchMock.mock.calls.find(
      ([input, init]) =>
        String(input).endsWith("/api/v1/ml/stockout/predict") && init?.method === "POST",
    );
    expect(predictCall).toBeDefined();
    const body = JSON.parse(String(predictCall?.[1]?.body)) as Record<string, unknown>;
    expect(body).toMatchObject({
      sku_id: "SKU-LOW-STOCK",
      available_qty: 30,
      avg_daily_demand: 12,
      open_po_qty: 100,
      next_po_expected_date: "2026-12-31",
      safety_stock_days: 7,
      reorder_point: 70,
      supplier_lead_time_days: 21,
      supplier_on_time_rate: 0.85,
      supplier_delay_count: 2,
      supplier_shipment_count: 20,
      supplier_concentration: 0.7,
      active_disruption: true,
      disruption_severity: "critical",
      supplier_substitutable: false,
      reference_date: "2026-12-25",
    });
    expect(onError).toHaveBeenCalledWith(null);

    await waitFor(() => {
      expect(
        screen.getByText("Supplier Delay Risk Predictions (Separate Model)"),
      ).toBeInTheDocument();
    });
    vi.unstubAllGlobals();
  });

  it("registers a stockout candidate from the model registry", async () => {
    const fetchMock = makeFetchMock();
    vi.stubGlobal("fetch", fetchMock);
    const onRefresh = vi.fn(async () => {});
    renderModels({ onRefresh });

    fireEvent.click(screen.getByRole("button", { name: "Evaluate Stockout Candidate" }));

    await waitFor(() => {
      const evaluateCall = fetchMock.mock.calls.find(
        ([input, init]) =>
          String(input).endsWith("/api/v1/ml/stockout/evaluate") && init?.method === "POST",
      );
      expect(evaluateCall).toBeDefined();
    });
    await waitFor(() => {
      expect(onRefresh).toHaveBeenCalled();
    });
    vi.unstubAllGlobals();
  });

  it("reports stockout prediction errors", async () => {
    const fetchMock = makeFetchMock(
      () =>
        new Response(
          JSON.stringify({
            error_code: "validation_error",
            message: "Stockout inputs are invalid",
            correlation_id: "corr-err",
          }),
          { status: 422, headers: { "Content-Type": "application/json" } },
        ),
    );
    vi.stubGlobal("fetch", fetchMock);
    const { onError } = renderModels({});
    fireEvent.click(screen.getByRole("button", { name: "Predict stockout risk" }));
    await waitFor(() => {
      expect(onError).toHaveBeenCalledWith("Stockout inputs are invalid");
    });
    expect(screen.queryByText("82.0%")).not.toBeInTheDocument();
    vi.unstubAllGlobals();
  });

  it("hides stockout write controls for readonly roles", () => {
    const readonlyFetch = makeFetchMock();
    vi.stubGlobal("fetch", readonlyFetch);
    renderModels({ canWrite: false, canAdmin: false });
    expect(screen.queryByRole("button", { name: "Predict stockout risk" })).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Evaluate Stockout Candidate" }),
    ).not.toBeInTheDocument();
    expect(
      screen.getByText("Read-only role: stockout prediction form is disabled."),
    ).toBeInTheDocument();
    vi.unstubAllGlobals();
  });
});
