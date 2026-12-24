import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { CommandCenterView } from "@/components/CommandCenterView";
import { IntelligenceFeedView } from "@/components/IntelligenceFeedView";
import { DecisionsApprovalsView } from "@/components/DecisionsApprovalsView";
import type { WorkspaceSnapshot, EventRow, ActionRow } from "@/lib/api";

const baseEvent: EventRow = {
  id: "11111111-1111-1111-1111-111111111111",
  title: "Kaohsiung port shutdown disrupts TWKHH cargo",
  category: "logistics",
  severity: "high",
  fingerprint: "fp-1",
  countries: ["TW"],
  port_codes: ["TWKHH"],
  keywords: [],
  prompt_injection_suspected: false,
  duplicate_count: 0,
  review_status: "unreviewed",
  published_at: null,
  retrieved_at: "2026-12-24T00:00:00Z",
  is_synthetic: true,
  corroboration_status: "corroborated",
  independent_source_count: 2,
  corroboration_score: "0.7500",
};

const baseAction: ActionRow = {
  id: "22222222-2222-2222-2222-222222222222",
  recommendation_id: null,
  action_type: "draft_supplier_communication",
  payload: {},
  payload_hash: "deadbeef",
  idempotency_key: "idem-1",
  approval_status: "approved",
  approved_payload_hash: "deadbeef",
  approval_expires_at: null,
  execution_status: "executed",
  dry_run: false,
  execution_result: {},
  verification_status: "verified",
  verification_evidence: {},
  attempts: 1,
  last_error: null,
  created_at: "2026-12-24T00:00:00Z",
  dispatch: {
    id: "33333333-3333-3333-3333-333333333333",
    action_id: "22222222-2222-2222-2222-222222222222",
    idempotency_key: "idem-1",
    target_url: "http://receiver.test/deliveries",
    payload_hash: "deadbeef",
    status: "verified",
    attempts: 1,
    last_status_code: 200,
    receipt_id: "receipt-abc123456789",
    response_json: {},
    last_error: null,
    dispatched_at: "2026-12-24T00:00:01Z",
    verified_at: "2026-12-24T00:00:02Z",
  },
};

const emptySnapshot = {
  suppliers: [],
  sites: [],
  skus: [],
  purchaseOrders: [],
  inventory: [],
  shipments: [],
  events: [baseEvent],
  investigations: [],
  scenarios: [],
  recommendations: [],
  actions: [],
  models: [],
  audit: [],
  usage: [],
} as unknown as WorkspaceSnapshot;

describe("v0.3 UI surfaces", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("CommandCenter hero banner shows corroboration provenance", () => {
    const onNavigate = vi.fn();
    render(
      <CommandCenterView
        data={emptySnapshot}
        health={null}
        submitting={false}
        canWrite={false}
        onNavigate={onNavigate}
        onSeedDemo={vi.fn()}
        onIngestSample={vi.fn()}
        onInvestigate={vi.fn()}
      />,
    );
    expect(screen.getByText(/corroborated · 2 sources/)).toBeInTheDocument();
    expect(screen.getByText(/0\.7500/)).toBeInTheDocument();
    expect(screen.getAllByText(/Kaohsiung port shutdown disrupts TWKHH cargo/).length).toBeGreaterThan(0);
  });

  it("IntelligenceFeedView corroboration drawer lists independent observations", async () => {
    const corroboration = {
      id: "44444444-4444-4444-4444-444444444444",
      source_id: null,
      source_key: "domain:reuters.com",
      source_domain: "reuters.com",
      source_url: "https://reuters.com/x",
      observed_title: "Reuters: Kaohsiung port shutdown",
      observed_at: "2026-12-24T00:00:00Z",
      reliability_score: 0.5,
      similarity_score: 0.5,
      match_kind: "origin",
    };
    const exposure = {
      event_id: baseEvent.id,
      overall_confidence: 0.8,
      affected_suppliers: [],
      affected_po_count: 0,
      affected_po_value: null,
      affected_sku_codes: [],
      gaps: [],
    };
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.endsWith(`/api/v1/exposure/events/${baseEvent.id}`)) {
        return new Response(JSON.stringify(exposure), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      if (url.endsWith(`/api/v1/events/${baseEvent.id}/corroborations`)) {
        return new Response(JSON.stringify([corroboration]), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      return new Response(JSON.stringify([]), { status: 200 });
    });
    vi.stubGlobal("fetch", fetchMock);

    render(
      <IntelligenceFeedView
        events={[baseEvent]}
        searchQuery=""
        canWrite={false}
        submitting={false}
        onInvestigate={vi.fn()}
        onIngestSample={vi.fn()}
        onRefresh={vi.fn(async () => {})}
        onError={vi.fn()}
      />,
    );

    await waitFor(() => {
      expect(screen.getByText(baseEvent.title)).toBeInTheDocument();
    });
    screen.getByText(baseEvent.title).click();
    await waitFor(() => {
      expect(screen.getByText(/Corroborating Observations \(1\)/)).toBeInTheDocument();
    });
    expect(screen.getByText("reuters.com")).toBeInTheDocument();
    expect(screen.getByText(/origin · rel 0\.5 · sim 0\.5/)).toBeInTheDocument();
    vi.unstubAllGlobals();
  });

  it("DecisionsApprovalsView shows dispatch receipt for verified action", () => {
    render(
      <DecisionsApprovalsView
        recommendations={[]}
        actions={[baseAction]}
        canWrite={false}
        canApprove={false}
        onRefresh={vi.fn(async () => {})}
        onError={vi.fn()}
      />,
    );
    expect(screen.getByText(/receipt receipt-abc123… \(verified\)/)).toBeInTheDocument();
  });
});
