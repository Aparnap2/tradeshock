import { expect, test } from "@playwright/test";

test("renders TradeShock shell with sign-in form and live readiness section", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "TradeShock" })).toBeVisible();
  await expect(page.getByText("Live Backend Readiness")).toBeVisible();
  await expect(page.getByRole("button", { name: "Sign in" }).first()).toBeVisible();
});

test("all twelve v0.2 surfaces are routed", async ({ page }) => {
  const routes = [
    "/",
    "/intelligence",
    "/investigations",
    "/exposure",
    "/suppliers",
    "/scenarios",
    "/decisions",
    "/monitoring",
    "/reports",
    "/models",
    "/audit",
    "/settings",
  ];
  for (const route of routes) {
    const response = await page.goto(route);
    expect(response?.status(), route).toBeLessThan(400);
    await expect(page.getByRole("heading", { name: "TradeShock" })).toBeVisible();
  }
});
