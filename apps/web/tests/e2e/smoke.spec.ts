import { expect, test } from "@playwright/test";

test("renders TradeShock shell with sign-in form and live readiness section", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "TradeShock" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "API Readiness" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Tenant Session" })).toBeVisible();
});
