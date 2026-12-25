import { createRequire } from "node:module";
import fs from "node:fs";
import path from "node:path";

const require = createRequire(import.meta.url);
const { chromium } = require(
  path.resolve(process.cwd(), "apps/web/node_modules/@playwright/test"),
);

const API_URL = process.env.DEMO_API_URL ?? "http://127.0.0.1:8000";
const WEB_URL = process.env.DEMO_WEB_URL ?? "http://127.0.0.1:3000";
const OUT_DIR = path.resolve(process.cwd(), "docs/assets/screenshots/v03");
const VIDEO_DIR = path.resolve(process.cwd(), "docs/assets");
const CHROME_PATH =
  process.env.CHROME_PATH ??
  "/home/aparna/.cache/ms-playwright/chromium-1259/chrome-linux64/chrome";

fs.mkdirSync(OUT_DIR, { recursive: true });

const STAMP = Date.now();
const EMAIL = `ops-${STAMP}@pacific-industrial.example`;
const PASSWORD = "DemoStrongPassword!2026";

async function apiPost(url, body, token = null) {
  const headers = { "Content-Type": "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  const res = await fetch(`${API_URL}${url}`, {
    method: "POST",
    headers,
    body: JSON.stringify(body),
  });
  const text = await res.text();
  if (!res.ok) {
    throw new Error(`POST ${url} failed: HTTP ${res.status} ${text}`);
  }
  return text ? JSON.parse(text) : null;
}

async function seedShowcaseTenant() {
  const reg = await apiPost("/api/v1/auth/register", {
    tenant_name: "Pacific Industrial Distributors",
    tenant_slug: `pacific-v03-${STAMP}`,
    email: EMAIL,
    display_name: "Operations Lead",
    password: PASSWORD,
  });
  const token = reg.access_token;

  await apiPost("/api/v1/imports/seed-synthetic-demo", {}, token);

  await apiPost(
    "/api/v1/documents",
    {
      title: "Kaohsiung Port Contingency Playbook (synthetic_validation_only)",
      source_ref: "playbook:twkhh-contingency-v1",
      content:
        "Synthetic fixture playbook. If Kaohsiung port (TWKHH) suffers a berth closure, escalate ETA confirmation immediately, activate alternate routing via Taichung/Taipei, expedite critical SKU-CTRL-400 inventory, and prepare split-allocation RFQ for a qualified backup supplier.",
      is_synthetic: true,
    },
    token,
  );

  // Two independent publication domains -> corroborated canonical event (score 0.7500).
  const e1 = await apiPost(
    "/api/v1/events/ingest",
    {
      title: "Kaohsiung port shutdown disrupts TWKHH cargo",
      body: "Synthetic fixture only. Major berth closure at Kaohsiung port in Taiwan (TWKHH) halts outbound container shipments.",
      severity: "high",
      source_url: "https://www.reuters.com/world/twkhh-berth-closure",
      is_synthetic: true,
    },
    token,
  );
  await apiPost(
    "/api/v1/events/ingest",
    {
      title: "Taiwan Kaohsiung port closes berths halting cargo shipments",
      body: "Synthetic fixture only. A berth closure at Kaohsiung port in Taiwan (TWKHH) halted outbound container cargo shipments.",
      severity: "high",
      source_url: "https://apnews.com/article/twkhh-berth-closure",
      is_synthetic: true,
    },
    token,
  );

  await apiPost(
    "/api/v1/events/ingest",
    {
      title: "Typhoon warning suspends Hai Phong VNHPH terminal operations",
      body: "Synthetic fixture only. Severe weather suspends vessel departures at Hai Phong, Vietnam (VNHPH).",
      severity: "high",
      source_url: "https://gcaptain.com/synthetic-vnhph-typhoon",
      is_synthetic: true,
    },
    token,
  );

  // Grounded 6-stage investigation (local bge-small-en-v1.5 + live LLM fallback chain).
  const inv = await apiPost(
    "/api/v1/investigations",
    {
      event_id: e1.id,
      include_conflict_demo: true,
      budget_tokens: 512,
      disruption_days: 30,
    },
    token,
  );

  // Deterministic best/base/worst scenario comparison.
  await apiPost(
    "/api/v1/scenarios",
    {
      investigation_id: inv.id,
      name: "Q1 TWKHH Outage Sensitivity (10d / 30d / 60d)",
      best_days: 10,
      base_days: 30,
      worst_days: 60,
      expedite_premium_rate: 0.2,
      alt_sourcing_premium_rate: 0.15,
    },
    token,
  );

  // Ranked recommendation -> action -> approve -> dispatch to controlled receiver -> verified receipt.
  const recsRes = await fetch(`${API_URL}/api/v1/recommendations`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  const recs = await recsRes.json();
  const topRec = recs[0];
  const act = await apiPost(
    "/api/v1/actions",
    {
      recommendation_id: topRec.id,
      action_type: topRec.action_type,
      payload: {
        recommendation_id: topRec.id,
        option_key: topRec.option_key,
        title: topRec.title,
        scope: "controlled_receiver_showcase",
      },
      idempotency_key: `showcase-v03-${STAMP}`,
      dry_run: false,
    },
    token,
  );
  await apiPost(`/api/v1/approvals/${act.id}`, { decision: "approved" }, token);
  await apiPost(`/api/v1/actions/${act.id}/execute`, { dry_run: false }, token);

  console.log(
    `Seeded showcase tenant. Investigation engine_mode=${inv.engine_mode} tokens=${inv.tokens_used} evidence=${inv.evidence.length}`,
  );
}

async function main() {
  await seedShowcaseTenant();

  const browser = await chromium.launch({
    executablePath: fs.existsSync(CHROME_PATH) ? CHROME_PATH : undefined,
    headless: true,
  });
  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    recordVideo: { dir: VIDEO_DIR, size: { width: 1280, height: 800 } },
  });
  const page = await context.newPage();

  await page.goto(WEB_URL, { waitUntil: "domcontentloaded" });
  await page.getByLabel("Work Email").fill(EMAIL);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.locator('button[type="submit"]').click();
  await page.getByText("Pacific Industrial Distributors").first().waitFor({ timeout: 15000 });
  await page.waitForTimeout(700);
  await page.screenshot({ path: path.join(OUT_DIR, "command-center.png"), fullPage: true });

  // Mobile Command Center (390x844)
  await page.setViewportSize({ width: 390, height: 844 });
  await page.waitForTimeout(350);
  const mobileOverflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  console.log(`mobile_overflow=${mobileOverflow}px`);
  await page.screenshot({ path: path.join(OUT_DIR, "mobile-command-center.png"), fullPage: false });
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.waitForTimeout(250);

  // Global Intelligence + open corroborated Kaohsiung event drawer (2 independent sources)
  await page.goto(`${WEB_URL}/intelligence`, { waitUntil: "domcontentloaded" });
  const kaohsiungRow = page.locator("tr", {
    hasText: "Kaohsiung port shutdown disrupts TWKHH cargo",
  });
  await kaohsiungRow.waitFor({ timeout: 15000 });
  await page.waitForTimeout(300);
  await kaohsiungRow.getByRole("button", { name: "Exposure" }).click();
  await page.getByText("Corroborating Observations").waitFor({ timeout: 15000 });
  await page.waitForTimeout(500);
  await page.screenshot({ path: path.join(OUT_DIR, "intelligence-corroborated.png"), fullPage: true });

  // Investigations (6-stage LIVE_LLM + wrapped trace + retrieved SOP)
  await page.goto(`${WEB_URL}/investigations`, { waitUntil: "domcontentloaded" });
  await page.getByText("Execution Trace").waitFor({ timeout: 15000 });
  await page.waitForTimeout(500);
  await page.screenshot({ path: path.join(OUT_DIR, "investigations.png"), fullPage: true });

  // Scenarios
  await page.goto(`${WEB_URL}/scenarios`, { waitUntil: "domcontentloaded" });
  await page.getByText("Q1 TWKHH Outage Sensitivity").waitFor({ timeout: 15000 });
  await page.waitForTimeout(450);
  await page.screenshot({ path: path.join(OUT_DIR, "scenarios.png"), fullPage: true });

  // Decisions & Approvals (verified controlled HTTP receiver receipt!)
  await page.goto(`${WEB_URL}/decisions`, { waitUntil: "domcontentloaded" });
  await page.getByText("http receiver dispatch").first().waitFor({ timeout: 15000 });
  await page.waitForTimeout(500);
  await page.screenshot({ path: path.join(OUT_DIR, "decisions-verified.png"), fullPage: true });

  // Audit trail
  await page.goto(`${WEB_URL}/audit`, { waitUntil: "domcontentloaded" });
  await page.getByText("Audit & Governance Explorer").waitFor({ timeout: 15000 });
  await page.waitForTimeout(450);
  await page.screenshot({ path: path.join(OUT_DIR, "audit.png"), fullPage: true });

  await page.close();
  const video = page.video();
  await context.close();
  await browser.close();

  if (video) {
    const src = await video.path();
    const dest = path.join(VIDEO_DIR, "v03-demo.webm");
    fs.renameSync(src, dest);
    console.log("Saved video:", dest);
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
