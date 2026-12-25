import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ScenarioIntelligenceView } from "@/components/ScenarioIntelligenceView";

const sandboxScenario = {
  id: "11111111-1111-1111-1111-111111111111",
  name: "Procurement sandbox",
  formula_version: "procurement_sandbox_v1.0.0",
  inputs_snapshot: {},
  outputs_snapshot: {
    formula_version: "procurement_sandbox_v1.0.0",
    scenario_name: "Procurement sandbox",
    delay_days: 14,
    injected_failure_mode: null,
    per_sku: [
      {
        sku_code: "SKU-SBX-001",
        currency: "USD",
        effective_daily_demand: "12.0000",
        incoming_units: "50.00",
        supply_units: "230.00",
        coverage_days: "19.17",
        stockout_days: "0.00",
        unmet_units: "0.00",
        lost_revenue: "0.00",
        lost_margin: "0.00",
        emergency_procurement_units: "0.00",
        emergency_procurement_premium_cost: "0.00",
        emergency_procurement_cost: "0.00",
        alternative_supplier_applicable: false,
        alternative_stockout_days: null,
        alternative_supplier_cost: null,
        missing_inputs: [],
        formula_version: "procurement_sandbox_v1.0.0",
      },
    ],
    aggregate: {
      total_stockout_days: "0.00",
      total_unmet_units: "0.00",
      stockout_sku_count: 0,
      currency_totals: [
        {
          currency: "USD",
          sku_count: 1,
          total_lost_revenue: "0.00",
          total_lost_margin: "0.00",
          total_emergency_procurement_premium_cost: "0.00",
          total_emergency_procurement_cost: "0.00",
          total_alternative_supplier_cost: null,
        },
      ],
      missing_inputs: [],
      formula_version: "procurement_sandbox_v1.0.0",
    },
  },
  missing_inputs: [],
  created_at: "2026-12-25T00:00:00Z",
};

describe("ScenarioIntelligenceView sandbox surface", () => {
  it("renders persisted procurement sandbox per-SKU outputs", () => {
    render(
      <ScenarioIntelligenceView
        scenarios={[sandboxScenario as never]}
        investigations={[]}
        canWrite={false}
        onRefresh={vi.fn()}
        onError={vi.fn()}
      />,
    );
    expect(screen.getByText("Procurement Sandbox")).toBeInTheDocument();
    expect(screen.getByText("SKU-SBX-001")).toBeInTheDocument();
    expect(screen.getByText("19.17")).toBeInTheDocument();
    expect(screen.getByText("Total stockout days")).toBeInTheDocument();
  });
});
