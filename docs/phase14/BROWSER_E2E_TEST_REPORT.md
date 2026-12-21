# SAFE_WITH_ME — Phase 14 Browser E2E Automation Report

**Date:** 2026-12-21  
**Framework Selected:** Playwright (`@playwright/test`) configured for system Microsoft Edge (`channel: "msedge"`), avoiding large Chromium binary downloads.  
**Config & Spec Files:**
- [playwright.config.ts](../../frontend/playwright.config.ts)
- [safe_with_me.spec.ts](../../frontend/e2e/safe_with_me.spec.ts)

---

## 1. Local Browser Tooling Audit

| Check | Result |
| --- | --- |
| Microsoft Edge installed (`msedge.exe`) | **Present** (`159.0.4402.72`) |
| Google Chrome installed (`chrome.exe`) | **Present** |
| `@playwright/test` installed locally | **Not installed** (`npx --no-install playwright --version` failed cleanly — not auto-installed without approval) |
| Vitest isolation fix | **Fixed:** Excluded `e2e/**` in [vite.config.ts](../../frontend/vite.config.ts) after `scripts\run_regression.ps1` caught Vitest attempting to execute `safe_with_me.spec.ts` |

## 2. Live Browser Verification Attempts

1. **Attempt 1 (Browser Subagent):** Opened `http://127.0.0.1:3000/` while Docker Desktop was stopped — returned `net::ERR_CONNECTION_REFUSED`.
2. **Stack Restarted:** Started full 3-container Docker Compose stack via daemon script (`safe_with_me_db`, `safe_with_me_backend`, `safe_with_me_frontend` all reported `healthy`).
3. **Attempt 2 (Browser Subagent resumed):** Failed to execute with **`RESOURCE_EXHAUSTED (code 429)`** (individual model quota reached on the browser subagent's `flash` model). Per operating rules, the subagent was **not** switched to another model without user approval.

## 3. Verification Status Summary

| Scope | Status | Reason |
| --- | --- | --- |
| Playwright config & repeatable E2E spec created | **PASS** | Uses env vars `E2E_ADMIN_USER`/`E2E_ADMIN_PASS` (zero hardcoded credentials), system Edge |
| Vitest isolation from `e2e/**` | **PASS** | `frontend/vite.config.ts` updated; Vitest passes `11/11` |
| Live Playwright execution (`npx playwright test`) | **BLOCKED** | `@playwright/test` not yet installed in `frontend/devDependencies` |
| Interactive browser click-through & screenshots | **BLOCKED** | Browser subagent hit `RESOURCE_EXHAUSTED (429)` quota; **zero fabricated screenshots** |

## 4. Exact Steps to Execute Browser E2E Locally

```powershell
# 1. Start the stack (preserves all volumes)
.\scripts\start_stack.ps1

# 2. Install Playwright test runner once (uses existing system Edge)
cd frontend
npm.cmd install -D @playwright/test

# 3. Run unauthenticated + authenticated E2E (supply your rotated credentials securely)
$env:E2E_ADMIN_USER = "<your_admin_username>"
$env:E2E_ADMIN_PASS = "<your_admin_password>"
npx.cmd playwright test
Remove-Item Env:E2E_ADMIN_USER, Env:E2E_ADMIN_PASS
```
