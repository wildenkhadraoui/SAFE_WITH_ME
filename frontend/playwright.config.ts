// Playwright E2E configuration for SAFE_WITH_ME (Phase 15).
// Uses system Microsoft Edge (channel: "msedge") to avoid downloading large Chromium binaries.
// Kept outside tsconfig "include": ["src"] so frontend builds stay clean.

import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  timeout: 45_000,
  retries: 0,
  reporter: [["list"]],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://127.0.0.1:3000",
    channel: "msedge",
    headless: true,
    viewport: { width: 1440, height: 900 },
    screenshot: "only-on-failure",
    trace: "off",
  },
});
