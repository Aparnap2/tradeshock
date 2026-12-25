import { createRequire } from "node:module";
import fs from "node:fs";
import path from "node:path";

const require = createRequire(import.meta.url);
const { chromium } = require(
  path.resolve(process.cwd(), "apps/web/node_modules/@playwright/test"),
);

const API_URL = process.env.DEMO_API_URL ?? "http://127.0.0.1:8000";
const WEB_URL = process.env.DEMO_WEB_URL ?? "http://127.0.0.1:3000";
const ASSETS_DIR = path.resolve(process.cwd(), "docs/assets");
const CHROME_PATH =
  process.env.CHROME_PATH ??
  "/home/aparna/.cache/ms-playwright/chromium-1259/chrome-linux64/chrome";

fs.mkdirSync(ASSETS_DIR, { recursive: true });

const STAMP = Date.now();
const DEMO_EMAIL = `ops-demo-${STAMP}@tradeshock.example`;
const DEMO_PASSWORD = "DemoStrongPassword!2026";

async function ensureDemoTenant() {
  const res = await fetch(`${API_URL}/api/v1/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      tenant_name: "Pacific Industrial Distributors",
      tenant_slug: `pacific-demo-${STAMP}`,
      email: DEMO_EMAIL,
      display_name: "Ops Manager",
      password: DEMO_PASSWORD,
    }),
  });
  if (!res.ok) {
    throw new Error(`Demo registration failed: HTTP ${res.status} ${await res.text()}`);
  }
}

async function main() {
  await ensureDemoTenant();

  const browser = await chromium.launch({
    executablePath: fs.existsSync(CHROME_PATH) ? CHROME_PATH : undefined,
    headless: true,
  });
  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    recordVideo: { dir: ASSETS_DIR, size: { width: 1280, height: 800 } },
  });
  const page = await context.newPage();
  const consoleErrors = [];
  page.on("pageerror", (err) => consoleErrors.push(`pageerror: ${err.message}`));
  page.on("console", (msg) => {
    if (msg.type() === "error") consoleErrors.push(`console.error: ${msg.text()}`);
  });

  await page.goto(WEB_URL, { waitUntil: "domcontentloaded" });
  await page.getByText("Ready").first().waitFor({ timeout: 15000 });
  await page.waitForTimeout(600);
  await page.screenshot({
    path: path.join(ASSETS_DIR, "01-signin-and-readiness.png"),
    fullPage: true,
  });

  await page.getByLabel("Work Email").fill(DEMO_EMAIL);
  await page.getByLabel("Password").fill(DEMO_PASSWORD);
  await page.locator('button[type="submit"]').click();
  await page.getByText("No supply-chain data or signals yet").first().waitFor({ timeout: 15000 });
  await page.waitForTimeout(400);

  await page.getByRole("button", { name: "Seed synthetic supply chain" }).click();
  await page.getByText("No external signals ingested").first().waitFor({ timeout: 15000 });
  await page.getByRole("button", { name: "Ingest synthetic port disruption" }).click();
  await page.getByText("Kaohsiung port shutdown disrupts TWKHH cargo").first().waitFor({ timeout: 15000 });
  await page.waitForTimeout(600);
  await page.screenshot({
    path: path.join(ASSETS_DIR, "02-command-center-seeded.png"),
    fullPage: true,
  });

  // Responsive checks across laptop, tablet, and mobile viewports
  const viewports = [
    { width: 1440, height: 900, file: null },
    { width: 1280, height: 720, file: "08-laptop-command-center.png" },
    { width: 768, height: 1024, file: "06-tablet-command-center.png" },
    { width: 390, height: 844, file: "05-mobile-command-center.png" },
  ];
  for (const vp of viewports) {
    await page.setViewportSize({ width: vp.width, height: vp.height });
    await page.waitForTimeout(300);
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
    );
    console.log(`viewport ${vp.width}x${vp.height} horizontal_overflow=${overflow}px`);
    if (vp.file) {
      await page.screenshot({
        path: path.join(ASSETS_DIR, vp.file),
        fullPage: false,
      });
    }
  }
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.waitForTimeout(200);

  // Trigger investigation -> lands on Investigation Workspace
  await page.getByRole("button", { name: "Investigate" }).first().click();
  await page.getByText("Conflicts Preserved").first().waitFor({ timeout: 15000 });
  await page.waitForTimeout(600);
  await page.screenshot({
    path: path.join(ASSETS_DIR, "03-investigation-evidence.png"),
    fullPage: true,
  });

  // Supply Network sanity check
  await page.getByRole("link", { name: /Suppliers/ }).first().click();
  await page.waitForTimeout(400);

  // Run scenario comparison
  await page.getByRole("link", { name: /Scenarios & Forecasts/ }).first().click();
  await page.waitForTimeout(300);
  await page.getByRole("button", { name: "Run Comparison" }).click();
  await page.getByText("Q1 Supplier Outage Sensitivity").first().waitFor({ timeout: 15000 });
  await page.waitForTimeout(500);
  await page.screenshot({
    path: path.join(ASSETS_DIR, "04-scenarios.png"),
    fullPage: true,
  });

  // Decisions & Approvals: queue -> approve -> execute dry-run -> verify
  await page.getByRole("link", { name: /Decision Workspace/ }).first().click();
  await page.waitForTimeout(300);
  await page.getByRole("button", { name: "Queue Approval Request" }).first().click();
  await page.getByRole("button", { name: "Approve" }).first().waitFor({ timeout: 15000 });
  await page.getByRole("button", { name: "Approve" }).first().click();
  await page.getByRole("button", { name: "Execute Dry-Run" }).first().waitFor({ timeout: 15000 });
  await page.getByRole("button", { name: "Execute Dry-Run" }).first().click();
  await page.getByText("verified").first().waitFor({ timeout: 15000 });
  await page.waitForTimeout(500);
  await page.screenshot({
    path: path.join(ASSETS_DIR, "04-decisions-approvals.png"),
    fullPage: true,
  });

  // Agent Operations (rendered inside the Models view)
  await page.getByRole("link", { name: /Models & Evaluation/ }).first().click();
  await page.getByText("LangGraph Runs").first().waitFor({ timeout: 15000 });
  await page.waitForTimeout(400);
  await page.screenshot({
    path: path.join(ASSETS_DIR, "07-agent-operations.png"),
    fullPage: true,
  });

  // Actual Audit & Governance Explorer
  await page.getByRole("link", { name: /Audit & Governance/ }).first().click();
  await page.getByText("Audit & Governance Explorer").first().waitFor({ timeout: 15000 });
  await page.waitForTimeout(500);
  await page.screenshot({
    path: path.join(ASSETS_DIR, "04-audit-trail.png"),
    fullPage: true,
  });

  if (consoleErrors.length > 0) {
    console.log("Browser console/page errors:", consoleErrors);
  } else {
    console.log("Zero browser console/page errors.");
  }

  await page.close();
  const video = page.video();
  await context.close();
  await browser.close();

  if (video) {
    const src = await video.path();
    const dest = path.join(ASSETS_DIR, "e2e-demo.webm");
    fs.renameSync(src, dest);
    console.log("Saved video:", dest);
  }
  console.log("Control tower E2E screenshots captured cleanly in", ASSETS_DIR);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
