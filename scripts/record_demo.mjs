// Records a slow, thorough ~4–5 minute HD walkthrough video of the entire SAFE_WITH_ME platform.
// Covers all 16 modules, Wazuh filter & raw alert JSON, VirusTotal/AbuseIPDB/OTX threat intel,
// synthetic IOC lookup, hybrid RAG search, LIVE Ollama qwen2.5:1.5b AI chat query & response,
// AI Model Lab, Datasets, Integrations, Settings, and immutable Audit Logs.
//
// Security: NEVER hardcodes credentials — supply SWM_USER and SWM_PASS via environment variables.
// Usage (PowerShell):
//   $env:SWM_USER = "wilden"; $env:SWM_PASS = "<your_password>"
//   node scripts/record_demo.mjs
//   Remove-Item Env:SWM_USER, Env:SWM_PASS

import { existsSync, mkdirSync, renameSync, rmSync } from "node:fs";
import path from "node:path";
import { chromium } from "../frontend/node_modules/@playwright/test/index.mjs";

const BASE = process.env.E2E_BASE_URL ?? "http://127.0.0.1:3000";
const USER = process.env.SWM_USER ?? "";
const PASS = process.env.SWM_PASS ?? "";
const DEMO_DIR = path.resolve("docs/demo");
const TMP_VIDEO_DIR = path.join(DEMO_DIR, ".tmp_video");
const FINAL_VIDEO = path.join(DEMO_DIR, "SAFE_WITH_ME_Full_Demo_Wazuh_Live.webm");

if (!USER || !PASS) {
  console.error("ERROR: Set SWM_USER and SWM_PASS environment variables first.");
  process.exit(1);
}

mkdirSync(DEMO_DIR, { recursive: true });
if (existsSync(TMP_VIDEO_DIR)) rmSync(TMP_VIDEO_DIR, { recursive: true, force: true });
mkdirSync(TMP_VIDEO_DIR, { recursive: true });

async function showCaption(page, step, title, subtitle) {
  await page.evaluate(
    ({ step, title, subtitle }) => {
      let bar = document.getElementById("swm-demo-caption");
      if (!bar) {
        bar = document.createElement("div");
        bar.id = "swm-demo-caption";
        Object.assign(bar.style, {
          position: "fixed",
          bottom: "18px",
          left: "50%",
          transform: "translateX(-50%)",
          zIndex: "99999",
          display: "flex",
          alignItems: "center",
          gap: "12px",
          padding: "11px 20px",
          borderRadius: "12px",
          background: "rgba(7, 8, 26, 0.94)",
          border: "1px solid rgba(0, 212, 255, 0.55)",
          boxShadow: "0 12px 34px rgba(0,0,0,0.65), 0 0 22px rgba(0,212,255,0.22)",
          color: "#eef3ff",
          fontFamily: "Segoe UI, system-ui, sans-serif",
          maxWidth: "84%",
          pointerEvents: "none",
        });
        document.body.appendChild(bar);
      }
      bar.innerHTML =
        `<span style="font-family:Consolas,monospace;font-size:11px;font-weight:700;padding:3px 9px;border-radius:6px;background:linear-gradient(135deg,#0099d6,#ff2e97);color:#fff;white-space:nowrap">${step}</span>` +
        `<div style="min-width:0"><div style="font-size:13.5px;font-weight:700;color:#fff">${title}</div>` +
        `<div style="font-size:11.5px;color:#a9bcf0">${subtitle}</div></div>`;
    },
    { step, title, subtitle }
  );
}

async function scrollMain(page, y, waitMs = 3500) {
  await page.evaluate((top) => {
    window.scrollTo({ top, behavior: "smooth" });
    const main = document.querySelector("main");
    if (main) main.scrollTo({ top, behavior: "smooth" });
  }, y);
  await page.waitForTimeout(waitMs);
}

async function scrollToTop(page, waitMs = 1200) {
  await scrollMain(page, 0, waitMs);
}

async function clickNav(page, label) {
  await page.getByRole("button", { name: new RegExp(`^${label}$`, "i") }).click();
  await scrollToTop(page, 900);
}

async function slowType(locator, text, delay = 42) {
  await locator.click();
  await locator.fill("");
  await locator.pressSequentially(text, { delay });
}

const startedAt = Date.now();
const browser = await chromium.launch({ channel: "msedge", headless: true });
let videoPath = "";

try {
  const context = await browser.newContext({
    viewport: { width: 1440, height: 810 },
    recordVideo: {
      dir: TMP_VIDEO_DIR,
      size: { width: 1280, height: 720 },
    },
  });
  const page = await context.newPage();

  // --- 01: Zero-Trust Unauthenticated Overview + Dependency Probe (~16s) ---
  await page.goto(BASE, { waitUntil: "networkidle" });
  await showCaption(
    page,
    "01 / 16",
    "SAFE_WITH_ME v0.1.0 — AI-Powered Defensive SOC Platform",
    "Local-first 3-container Docker deployment • Autonomous Response DISABLED • Zero fabricated telemetry"
  );
  await page.waitForTimeout(5000);
  await page.getByRole("button", { name: /Check Dependencies/i }).click();
  await page.getByText("Live Dependency Health").waitFor({ timeout: 20_000 });
  await showCaption(
    page,
    "01 / 16",
    "Live 8-Dependency Health Probe",
    "API, PostgreSQL 16, Ollama, qwen2.5:1.5b, ChromaDB, CPU ONNX embeddings, datasets & uploads — all HEALTHY"
  );
  await page.waitForTimeout(7000);

  // --- 02: RBAC Sign In (~14s) ---
  await clickNav(page, "Administration");
  await page.getByText("Sign in to SAFE_WITH_ME").waitFor({ timeout: 10_000 });
  await showCaption(
    page,
    "02 / 16",
    "Zero-Trust Authentication & RBAC Login Gate",
    "bcrypt (cost=12) password hashing, SHA-256 opaque sessions, per-IP rate limiting & brute-force lockout"
  );
  await page.waitForTimeout(4500);
  await page.getByLabel("Username").fill(USER);
  await page.getByLabel("Password").fill(PASS);
  await page.waitForTimeout(1200);
  await page.getByRole("button", { name: /^Sign In$/i }).click();
  await page.getByText("DISABLED (SAFE)").waitFor({ timeout: 15_000 });
  await page.waitForTimeout(3000);

  // --- 03: Comprehensive SIEM Dashboard (~26s) ---
  await clickNav(page, "Overview");
  await page.getByRole("heading", { name: "SOC Overview" }).waitFor({ timeout: 10_000 });
  await showCaption(
    page,
    "03 / 16",
    "Neon Cyber Shield SIEM Overview Dashboard",
    "Real live severity cards (Critical / High / Medium / Low), active alerts, donut & timeline charts"
  );
  await page.waitForTimeout(7000);
  await scrollMain(page, 520, 6500);
  await showCaption(
    page,
    "03 / 16",
    "Top Offenses, Recent Incidents & Telemetry Log Timeline",
    "Every row comes from PostgreSQL and clearly separates REAL vs SYNTHETIC origin badges"
  );
  await scrollMain(page, 1060, 6500);
  await scrollMain(page, 1580, 5000);
  await scrollToTop(page, 1200);

  // --- 04: Events Explorer + WAZUH Alert Inspection (~26s) ---
  await clickNav(page, "Events Explorer");
  await showCaption(
    page,
    "04 / 16",
    "Events Explorer — Multi-Source Normalized Telemetry",
    "Suricata EVE, Windows Sysmon/Security, Linux auth.log & Wazuh with SHA-256 deduplication"
  );
  await page.waitForTimeout(5500);
  const srcSelect = page.locator("select").first();
  if (await srcSelect.count()) {
    await srcSelect.selectOption("wazuh").catch(() => {});
    const applyBtn = page.getByRole("button", { name: /^Apply$/i });
    if (await applyBtn.count()) await applyBtn.click();
    await showCaption(
      page,
      "04 / 16",
      "Wazuh SIEM Telemetry Filter",
      "Filtering normalized events strictly to source=wazuh and opening the preserved raw Wazuh JSON payload"
    );
    await page.waitForTimeout(4000);
  }
  const wazuhRow = page.locator("tbody tr").first();
  if (await wazuhRow.count()) {
    await wazuhRow.click();
    await page.waitForTimeout(7500);
    await page.keyboard.press("Escape").catch(() => {});
    const closeBtn = page.getByRole("button", { name: /close/i });
    if (await closeBtn.count()) await closeBtn.first().click().catch(() => {});
  }
  if (await srcSelect.count()) {
    await srcSelect.selectOption("").catch(() => {});
    const applyBtn = page.getByRole("button", { name: /^Apply$/i });
    if (await applyBtn.count()) await applyBtn.click();
  }
  await page.waitForTimeout(2500);

  // --- 05: Detection Rules (~14s) ---
  await clickNav(page, "Detection Rules");
  await showCaption(
    page,
    "05 / 16",
    "Configurable Detection Engine (7 Rules)",
    "SSH brute force, encoded PowerShell, network scanning, FIM/syscheck & sudo escalation — linked to MITRE"
  );
  await page.waitForTimeout(6500);
  await scrollMain(page, 480, 6000);

  // --- 06: Alerts Triage (~18s) ---
  await clickNav(page, "Alerts");
  await showCaption(
    page,
    "06 / 16",
    "Alerts Management & Audited Bulk Triage",
    "Deduplicated alerts sorted by explainable EGAP risk score — inspecting the top CRITICAL alert"
  );
  await page.waitForTimeout(4500);
  const firstAlert = page.locator("tbody tr").first();
  if (await firstAlert.count()) {
    await firstAlert.click();
    await page.waitForTimeout(8500);
  }
  await scrollMain(page, 380, 4000);

  // --- 07: Alert Correlation (~14s) ---
  await clickNav(page, "Correlation");
  await showCaption(
    page,
    "07 / 16",
    "Union-Find Alert Correlation Engine",
    "Groups related alerts by host, user, IP & time window — never mixes real and synthetic telemetry"
  );
  await page.waitForTimeout(6500);
  await scrollMain(page, 460, 5500);

  // --- 08: Explainable Risk Analysis + Simulator (~18s) ---
  await clickNav(page, "Risk Analysis");
  await showCaption(
    page,
    "08 / 16",
    "Explainable 0–100 EGAP Risk Scoring Model",
    "R = 0.30S + 0.25C + 0.20T + 0.15A + 0.10F + repetition bonus — testing the interactive simulator"
  );
  await page.waitForTimeout(5000);
  await page.getByRole("button", { name: /Compute Explainable Score/i }).click();
  await page.waitForTimeout(8000);
  await scrollMain(page, 450, 4000);

  // --- 09: Threat Intelligence (VirusTotal, AbuseIPDB & AlienVault OTX!) (~28s) ---
  await clickNav(page, "Threat Intelligence");
  await showCaption(
    page,
    "09 / 16",
    "Threat Intelligence — VirusTotal, AbuseIPDB & AlienVault OTX",
    "All 3 external API keys configured securely server-side (.env) • standby until explicit outbound trigger"
  );
  await page.waitForTimeout(7500);

  // Add a safe synthetic IOC matching our existing Windows Failed Logon alert IP (198.51.100.88)
  const valInput = page.getByPlaceholder(/203\.0\.113\.77/i);
  const labelInput = page.getByPlaceholder(/Demo C2 IP/i);
  if (await valInput.count() && await labelInput.count()) {
    await slowType(valInput, "198.51.100.88", 45);
    await slowType(labelInput, "Demo Auth Brute IP (VT/AbuseIPDB/OTX)", 32);
    await showCaption(
      page,
      "09 / 16",
      "Adding & Looking Up a Synthetic Threat Indicator (IOC)",
      "Tagged explicitly as SYNTHETIC • matched locally against alerts without leaking private logs externally"
    );
    await page.getByRole("button", { name: /^Add IOC$/i }).click();
    await page.waitForTimeout(5000);
    const searchIoc = page.getByPlaceholder(/Search indicators/i);
    if (await searchIoc.count()) {
      await slowType(searchIoc, "198.51.100.88", 50);
      await page.waitForTimeout(6000);
    }
  }
  await scrollMain(page, 400, 4500);

  // --- 10: MITRE ATT&CK Verified Catalog (~14s) ---
  await clickNav(page, "MITRE ATT&CK");
  await showCaption(
    page,
    "10 / 16",
    "Verified Local MITRE ATT&CK Catalog",
    "Maps detection rules & alerts to verified technique IDs — used server-side to flag hallucinated LLM IDs"
  );
  await page.waitForTimeout(6500);
  await scrollMain(page, 460, 5500);

  // --- 11: Incident Management & SIMULATED Response (~18s) ---
  await clickNav(page, "Incidents");
  await showCaption(
    page,
    "11 / 16",
    "Incident Case Lifecycle & Simulation-Only Response",
    "Full lifecycle, timeline (system vs human), notes, evidence & human-approved SIMULATED containment"
  );
  await page.waitForTimeout(4500);
  const incCard = page.getByText(/PHASE13_E2E/i).first();
  if (await incCard.count()) {
    await incCard.click();
    await page.waitForTimeout(5500);
    await scrollMain(page, 520, 6500);
  } else {
    await page.waitForTimeout(8000);
  }

  // --- 12: Knowledge Base — Hybrid RAG Search (~20s) ---
  await clickNav(page, "Knowledge Base");
  await showCaption(
    page,
    "12 / 16",
    "Knowledge Intelligence — ChromaDB + CPU ONNX Embeddings",
    "7 indexed defensive playbooks (49 vectors) — running live Hybrid (Vector + Keyword) retrieval"
  );
  await page.waitForTimeout(5000);
  const kbSearch = page.getByPlaceholder(/SSH brute force/i).first();
  if (await kbSearch.count()) {
    await slowType(kbSearch, "SSH brute force mitigation playbook", 42);
    await page.getByRole("button", { name: /^Search$/i }).click();
    await page.waitForTimeout(8000);
    await scrollMain(page, 420, 5000);
  }

  // --- 13: AI Security Analyst — LIVE REAL PROMPT TO qwen2.5:1.5b + RAG! (~38s) ---
  await clickNav(page, "AI Security Analyst");
  await showCaption(
    page,
    "13 / 16",
    "Local AI Security Analyst (Ollama qwen2.5:1.5b + Hybrid RAG)",
    "Typing a real defensive question live — 100% local inference, zero telemetry leaves this machine"
  );
  await page.waitForTimeout(4500);
  const newSessionBtn = page.getByRole("button", { name: /New Session/i });
  if (await newSessionBtn.count()) {
    await newSessionBtn.click();
    await page.waitForTimeout(1000);
  }
  const chatInput = page.getByLabel("Ask AI Security Analyst");
  await slowType(
    chatInput,
    "What defensive steps should a SOC analyst take after detecting SSH brute-force attempts and suspicious encoded PowerShell?",
    35
  );
  await page.waitForTimeout(1200);
  await page.getByRole("button", { name: /^Send$/i }).click();
  await showCaption(
    page,
    "13 / 16",
    "Running Live Local Inference via Ollama (qwen2.5:1.5b)...",
    "Retrieving defensive playbooks from ChromaDB & validating citations + MITRE IDs server-side"
  );

  // Wait up to 90s for real local LLM output to appear!
  await page
    .getByText(/Observed Evidence|AI Interpretation|Suggested Next Steps/i)
    .first()
    .waitFor({ timeout: 90_000 })
    .catch(() => {});
  await page.waitForTimeout(2000);
  await showCaption(
    page,
    "13 / 16",
    "Grounded AI Output — Evidence Separated from Interpretation",
    "Clearly separates Observed Evidence (DB), Retrieved Knowledge (RAG citations), Uncertainty & Next Steps"
  );
  await page.waitForTimeout(8000);
  await scrollMain(page, 420, 7000);
  await scrollMain(page, 840, 6000);

  // --- 14: Dataset Intelligence (~14s) ---
  await clickNav(page, "Dataset Intelligence");
  await showCaption(
    page,
    "14 / 16",
    "Dataset Intelligence & Hugging Face Evaluation Catalog",
    "10 curated cybersecurity datasets with provenance, license badges, leakage-free splits & rule metrics"
  );
  await page.waitForTimeout(6500);
  await scrollMain(page, 480, 5500);

  // --- 15: AI Model Laboratory (~20s) ---
  await clickNav(page, "AI Model Laboratory");
  await showCaption(
    page,
    "15 / 16",
    "AI Model Laboratory & Adversarial Security v3",
    "Hallucinations 10%→0% • Evidence 70%→85% • Hybrid RAG 28.1 ms • Security v3: 26/26 caught, 0% benign FP"
  );
  await page.waitForTimeout(7500);
  await scrollMain(page, 620, 6000);
  await scrollMain(page, 1200, 5500);

  // --- 16: Integrations (ALL GREEN — Wazuh LIVE CONNECTED!), Settings & Admin Audit Logs (~30s) ---
  await clickNav(page, "Integrations");
  await page.getByText("CONNECTED", { exact: false }).first().waitFor({ timeout: 20_000 }).catch(() => {});
  await showCaption(
    page,
    "16 / 16",
    "Live Integration Health — Wazuh SIEM CONNECTED (API v4.14.7)",
    "All 10 cards green: Wazuh LIVE (3 agents), Parsers READY, Ollama READY, ChromaDB READY, VT/AbuseIPDB/OTX STANDBY"
  );
  await page.waitForTimeout(10_000);
  await scrollMain(page, 380, 4500);

  await clickNav(page, "Settings");
  await showCaption(
    page,
    "16 / 16",
    "Settings, Guardrails & Sanitized SOC Exports",
    "22 granted admin permissions • Autonomous Response DISABLED • CWE-1236 safe JSON/CSV report export"
  );
  await page.waitForTimeout(6500);

  await clickNav(page, "Administration");
  await showCaption(
    page,
    "16 / 16",
    "Administration — Users, Active Sessions & Immutable Audit Logs",
    "Every login, IOC addition, RAG query & AI request recorded in PostgreSQL with zero secret leakage"
  );
  await page.waitForTimeout(6000);
  await scrollMain(page, 560, 6000);

  // Closing banner & clean logout
  await showCaption(
    page,
    "COMPLETE",
    "SAFE_WITH_ME v0.1.0 — Full-Stack Defensive AI SOC Platform",
    "github.com/wildenkhadraoui/SAFE_WITH_ME  •  Simulation-Only  •  Local-First Privacy  •  Thank You!"
  );
  await page.waitForTimeout(4500);

  await page.getByTitle("Sign out").click();
  await page.waitForTimeout(1500);

  const vid = page.video();
  await context.close();
  if (vid) videoPath = await vid.path();
} finally {
  await browser.close();
}

const elapsedSec = Math.round((Date.now() - startedAt) / 1000);
if (videoPath && existsSync(videoPath)) {
  if (existsSync(FINAL_VIDEO)) rmSync(FINAL_VIDEO, { force: true });
  renameSync(videoPath, FINAL_VIDEO);
  rmSync(TMP_VIDEO_DIR, { recursive: true, force: true });
  console.log(`DEMO_VIDEO_SAVED: ${FINAL_VIDEO} (~${elapsedSec}s wall-clock)`);
} else {
  console.error("ERROR: Video file was not created.");
  process.exit(1);
}
