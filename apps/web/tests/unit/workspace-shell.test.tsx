import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { WorkspaceShell } from "@/components/WorkspaceShell";

describe("WorkspaceShell", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders unavailable state honestly on sign-in screen when backend is unreachable", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new Error("Connection refused"));

    render(<WorkspaceShell />);

    await waitFor(() => {
      expect(screen.getByText("Unavailable")).toBeInTheDocument();
    });
    expect(screen.getByRole("alert")).toHaveTextContent("Connection refused");
    expect(screen.getAllByRole("button", { name: "Sign in" }).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByRole("button", { name: "Create tenant" })).toBeInTheDocument();
  });

  it("renders enterprise Command Center with live persisted empty states", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.endsWith("/api/v1/health/ready")) {
        return new Response(
          JSON.stringify({
            status: "ok",
            service: "tradeshock-api",
            environment: "test",
            components: [{ name: "database", status: "healthy", latency_ms: 2.1 }],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      if (url.endsWith("/api/v1/auth/me")) {
        return new Response(
          JSON.stringify({
            user_id: "11111111-1111-1111-1111-111111111111",
            email: "ops@acme.example",
            display_name: "Ops Manager",
            tenant_id: "22222222-2222-2222-2222-222222222222",
            tenant_name: "Acme Imports",
            role: "owner",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      return new Response(JSON.stringify([]), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    });

    render(<WorkspaceShell />);

    await waitFor(() => {
      expect(screen.getByText("Acme Imports")).toBeInTheDocument();
      expect(screen.getByText("No supply-chain data or signals yet")).toBeInTheDocument();
    });
    expect(screen.getByRole("link", { name: /Global Intelligence/ })).toBeInTheDocument();
    expect(
      screen.getAllByRole("link", { name: /Decision Workspace/ }).length,
    ).toBeGreaterThanOrEqual(1);
    expect(screen.getByRole("link", { name: /Models & Evaluation/ })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Monitoring & Alerts/ })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Business Exposure/ })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Reports/ })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Settings/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Seed synthetic supply chain" })).toBeInTheDocument();
  });
});
