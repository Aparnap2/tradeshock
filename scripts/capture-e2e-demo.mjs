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
      tenant_name: "Pacific Industrial Distributors (Demo)",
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
    viewport: { width: 1280, height: 720 },
    recordVideo: { dir: ASSETS_DIR, size: { width: 1280, height: 720 } },
  });
  const page = await context.newPage();

  await page.goto(WEB_URL, { waitUntil: "networkidle" });
  await page.getByText("Ready").waitFor({ timeout: 10000 });
  await page.waitForTimeout(700);
  await page.screenshot({
    path: path.join(ASSETS_DIR, "01-signin-and-readiness.png"),
    fullPage: true,
  });

  await page.getByLabel("Email").fill(DEMO_EMAIL);
  await page.getByLabel("Password").fill(DEMO_PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.getByText("Signed in").waitFor({ timeout: 10000 });
  await page.waitForTimeout(500);

  await page.getByRole("button", { name: "Seed synthetic dataset" }).click();
  await page.waitForFunction(() => document.body.innerText.includes("Suppliers\n3"), {
    timeout: 10000,
  });
  await page.getByRole("button", { name: "Ingest synthetic event" }).click();
  await page.waitForFunction(() => document.body.innerText.includes("Events\n1"), {
    timeout: 10000,
  });
  await page.waitForTimeout(700);
  await page.screenshot({
    path: path.join(ASSETS_DIR, "02-command-center-seeded.png"),
    fullPage: true,
  });

  await page.getByRole("tab", { name: "Events" }).click();
  await page.waitForTimeout(500);
  await page.getByRole("button", { name: "Investigate" }).click();
  await page.waitForTimeout(900);

  await page.getByRole("tab", { name: "Investigations" }).click();
  await page.getByText("decision_ready").waitFor({ timeout: 10000 });
  await page.waitForTimeout(700);
  await page.screenshot({
    path: path.join(ASSETS_DIR, "03-investigation-evidence.png"),
    fullPage: true,
  });

  await page.getByRole("tab", { name: "Audit" }).click();
  await page.waitForTimeout(700);
  await page.screenshot({
    path: path.join(ASSETS_DIR, "04-audit-trail.png"),
    fullPage: true,
  });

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
  console.log("Demo screenshots captured cleanly in", ASSETS_DIR);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
