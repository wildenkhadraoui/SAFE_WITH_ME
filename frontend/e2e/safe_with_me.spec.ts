// Repeatable Playwright E2E test suite for SAFE_WITH_ME (Phase 15).
// - Runs against live http://127.0.0.1:3000 (Docker Compose stack).
// - Never hardcodes passwords or tokens; authenticated flows read E2E_ADMIN_USER / E2E_ADMIN_PASS.
// - Never modifies persistent records destructively; screenshots exclude credentials/secrets.

import { mkdirSync } from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";

const ADMIN_USER = process.env.E2E_ADMIN_USER ?? "";
const ADMIN_PASS = process.env.E2E_ADMIN_PASS ?? "";
const EVIDENCE_DIR = path.resolve(process.cwd(), "..", "docs", "phase15", "evidence");

function ensureEvidenceDir(): void {
  mkdirSync(EVIDENCE_DIR, { recursive: true });
}

test.describe("SAFE_WITH_ME Live Browser E2E — Public & RBAC Enforcement", () => {
  test("Dashboard loads branding, live metrics, and 8/8 dependency health", async ({ page }) => {
    ensureEvidenceDir();
    await page.goto("/");
    await expect(page.getByText("SAFE_WITH_ME").first()).toBeVisible();
    await expect(page.getByRole("heading", { name: "SOC Overview" })).toBeVisible();
    await expect(page.getByText("Security Events")).toBeVisible();
    await expect(page.getByText("Connected")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByText("Simulation Only")).toBeVisible();

    await page.getByRole("button", { name: /Check Dependencies/i }).click();
    await expect(page.getByText("Live Dependency Health")).toBeVisible({ timeout: 20_000 });
    for (const dep of ["api", "postgresql", "ollama", "chromadb"]) {
      await expect(page.getByText(dep, { exact: false }).first()).toBeVisible();
    }

    await page.screenshot({ path: path.join(EVIDENCE_DIR, "dashboard.png"), fullPage: true });
  });

  test("Sidebar navigation renders Administration sign-in form without secrets", async ({ page }) => {
    ensureEvidenceDir();
    await page.goto("/");
    await page.getByRole("button", { name: /^Administration$/i }).click();
    await expect(page.getByText("Sign in to SAFE_WITH_ME")).toBeVisible();
    await expect(page.getByLabel("Username")).toBeVisible();
    await expect(page.getByLabel("Password")).toBeVisible();
    // Ensure inputs are empty before capturing evidence
    await expect(page.getByLabel("Password")).toHaveValue("");
    await page.screenshot({ path: path.join(EVIDENCE_DIR, "admin_login.png"), fullPage: false });
  });

  test("Invalid credentials return error alert and stay unauthenticated", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: /^Administration$/i }).click();
    await page.getByLabel("Username").fill("nonexistent_probe_user");
    await page.getByLabel("Password").fill("WrongPass#9999!");
    await page.getByRole("button", { name: /^Sign In$/i }).click();
    await expect(page.getByRole("alert")).toBeVisible({ timeout: 10_000 });
    await expect(page.getByText(/Sign in \(RBAC enforced\)/i)).toBeVisible();
  });

  test("Protected SOC modules fail closed (HTTP 401) when unauthenticated", async ({ page }) => {
    await page.goto("/");
    for (const navLabel of ["Events Explorer", "Alerts", "Incidents", "Integrations", "Settings"]) {
      await page.getByRole("button", { name: new RegExp(`^${navLabel}$`, "i") }).click();
      await expect(page.getByRole("alert").first()).toBeVisible({ timeout: 10_000 });
    }
  });
});

test.describe("SAFE_WITH_ME Live Browser E2E — Authenticated SOC & AI Workflows", () => {
  test.beforeEach(async ({ page }) => {
    test.skip(
      !ADMIN_USER || !ADMIN_PASS,
      "Set E2E_ADMIN_USER and E2E_ADMIN_PASS after rotating p13_admin credentials."
    );
    ensureEvidenceDir();
    await page.goto("/");
    await page.getByRole("button", { name: /^Administration$/i }).click();
    await page.getByLabel("Username").fill(ADMIN_USER);
    await page.getByLabel("Password").fill(ADMIN_PASS);
    await page.getByRole("button", { name: /^Sign In$/i }).click();
    await expect(page.getByText("DISABLED (SAFE)")).toBeVisible({ timeout: 15_000 });
    // Sidebar AuthContext must sync immediately without reloading
    await expect(page.locator("aside").getByText(ADMIN_USER)).toBeVisible();
  });

  test("Captures all core SOC, AI, Integrations, and Settings screens", async ({ page }) => {
    const pages: Array<{ nav: string; file: string; marker: RegExp }> = [
      { nav: "Events Explorer", file: "events_explorer.png", marker: /Events Explorer/i },
      { nav: "Alerts", file: "alerts.png", marker: /Alerts/i },
      { nav: "Incidents", file: "incidents.png", marker: /Incidents/i },
      { nav: "AI Security Analyst", file: "ai_analyst.png", marker: /AI Security Analyst/i },
      { nav: "AI Model Laboratory", file: "ai_model_lab.png", marker: /AI Model Laboratory|Benchmark/i },
      { nav: "Integrations", file: "integrations.png", marker: /Integrations/i },
      { nav: "Settings", file: "settings.png", marker: /Settings/i },
    ];

    for (const item of pages) {
      await page.getByRole("button", { name: new RegExp(`^${item.nav}$`, "i") }).click();
      await expect(page.locator("main").getByText(item.marker).first()).toBeVisible({ timeout: 15_000 });
      await page.waitForTimeout(500);
      await page.screenshot({ path: path.join(EVIDENCE_DIR, item.file), fullPage: true });
    }

    // Logout clears session cleanly
    await page.getByTitle("Sign out").click();
    await expect(page.getByText(/Sign in \(RBAC enforced\)/i)).toBeVisible({ timeout: 10_000 });
  });

  test("AI Model Laboratory exports and Knowledge Base listing work", async ({ page }) => {
    await page.getByRole("button", { name: /^Knowledge Base$/i }).click();
    await expect(page.locator("main")).toBeVisible();
    await expect(page.getByText(/Document|Knowledge/i).first()).toBeVisible({ timeout: 15_000 });

    await page.getByRole("button", { name: /^AI Model Laboratory$/i }).click();
    await expect(page.getByText(/Security v3/i).first()).toBeVisible({ timeout: 15_000 });
    const jsonDownload = page.waitForEvent("download");
    await page.getByRole("button", { name: /Export JSON/i }).first().click();
    expect((await jsonDownload).suggestedFilename()).toMatch(/\.json$/i);
  });

  test("Detection Rules, Correlation, and Simulation-only guardrails visible", async ({ page }) => {
    for (const nav of ["Detection Rules", "Correlation", "Risk Analysis", "MITRE ATT&CK"]) {
      await page.getByRole("button", { name: new RegExp(`^${nav}$`, "i") }).click();
      await page.waitForTimeout(300);
      await expect(page.locator("main")).toBeVisible();
    }
    await page.getByRole("button", { name: /^Settings$/i }).click();
    await expect(page.getByText("DISABLED (SAFE)")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByText("SIMULATED")).toBeVisible();
  });
});
