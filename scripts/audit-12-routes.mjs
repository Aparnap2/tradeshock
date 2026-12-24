import { createRequire } from "node:module";
import fs from "node:fs";
import path from "node:path";

const require = createRequire(import.meta.url);
const { chromium } = require(
  path.resolve(process.cwd(), "apps/web/node_modules/@playwright/test"),
);

const API_URL = process.env.DEMO_API_URL ?? "http://127.0.0.1:8000";
const WEB_URL = process.env.DEMO_WEB_URL ?? "http://127.0.0.1:3010";
const CHROME_PATH =
  process.env.CHROME_PATH ??
  "/home/aparna/.cache/ms-playwright/chromium-1259/chrome-linux64/chrome";

const ROUTES = [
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

const VIEWPORTS = [
  { width: 1440, height: 900 },
  { width: 1280, height: 720 },
  { width: 768, height: 1024 },
  { width: 390, height: 844 },
];

async function main() {
  const stamp = Date.now();
  const email = `audit-${stamp}@example.com`;
  const password = "AuditStrongPassword!2026";
  const reg = await fetch(`${API_URL}/api/v1/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      tenant_name: "Audit Sweep Co",
      tenant_slug: `audit-sweep-${stamp}`,
      email,
      display_name: "Audit Lead",
      password,
    }),
  });
  if (!reg.ok) throw new Error(`register failed: ${reg.status}`);
  const { access_token: token } = await reg.json();
  await fetch(`${API_URL}/api/v1/imports/seed-synthetic-demo`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
  });

  const browser = await chromium.launch({
    executablePath: fs.existsSync(CHROME_PATH) ? CHROME_PATH : undefined,
    headless: true,
  });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();

  const pageErrors = [];
  const consoleErrors = [];
  page.on("pageerror", (e) => pageErrors.push(e.message));
  page.on("console", (msg) => {
    if (msg.type() === "error") consoleErrors.push(msg.text());
  });

  await page.goto(WEB_URL, { waitUntil: "domcontentloaded" });
  await page.getByLabel("Work Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.locator('button[type="submit"]').click();
  await page.getByText("Audit Sweep Co").first().waitFor({ timeout: 15000 });

  const overflows = [];
  for (const route of ROUTES) {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto(`${WEB_URL}${route}`, { waitUntil: "domcontentloaded" });
    await page.waitForTimeout(350);
    for (const vp of VIEWPORTS) {
      await page.setViewportSize(vp);
      await page.waitForTimeout(120);
      const ov = await page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
      );
      if (ov > 0) overflows.push(`${route}@${vp.width}x${vp.height}=${ov}px`);
    }
  }

  await browser.close();
  // One 401 on initial /auth/me before sign-in is expected.
  const unexpectedConsole = consoleErrors.filter((e) => !e.includes("401 (Unauthorized)"));
  console.log(
    JSON.stringify(
      {
        routes_tested: ROUTES.length,
        viewports_tested: VIEWPORTS.length,
        page_errors: pageErrors,
        unexpected_console_errors: unexpectedConsole,
        horizontal_overflows: overflows,
      },
      null,
      2,
    ),
  );
  if (pageErrors.length || unexpectedConsole.length || overflows.length) {
    process.exit(1);
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
