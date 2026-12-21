# SAFE_WITH_ME — Phase 15 Browser E2E Test Results

**Date:** 2026-12-21  
**Framework:** `@playwright/test` `1.66.1` (devDependency only, `PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1`)  
**Browser:** System Microsoft Edge (`channel: "msedge"`, headless, `1440×900`)  
**Target URL:** `http://127.0.0.1:3000` (live 3-container Docker Compose stack, **8/8 dependencies `healthy`**)  
**Config & Spec:** [playwright.config.ts](../../frontend/playwright.config.ts), [safe_with_me.spec.ts](../../frontend/e2e/safe_with_me.spec.ts)

---

## 1. Execution Summary

```text
Running 7 tests using 1 worker
  ok 1  Dashboard loads branding, live metrics, and 8/8 dependency health (742ms)
  ok 2  Sidebar navigation renders Administration sign-in form without secrets (376ms)
  ok 3  Invalid credentials return error alert and stay unauthenticated (381ms)
  ok 4  Protected SOC modules fail closed (HTTP 401) when unauthenticated (654ms)
  -  5  Captures all core SOC, AI, Integrations, and Settings screens (SKIPPED)
  -  6  AI Model Laboratory exports and Knowledge Base listing work (SKIPPED)
  -  7  Detection Rules, Correlation, and Simulation-only guardrails visible (SKIPPED)

  3 skipped
  4 passed (3.9s)
PLAYWRIGHT_EXIT=0
```

---

## 2. Why Authenticated Tests (5–7) Were Skipped

Tests 5–7 are **intentionally gated** on `E2E_ADMIN_USER` and `E2E_ADMIN_PASS`. Per strict security rules:
- Existing `p13_admin` holds an unlogged ephemeral CSPRNG password from Phase 13.
- Unknown passwords were **not** recovered, bypassed, or silently overwritten in SQL.
- Once the operator interactively rotates `p13_admin` via [rotate_user_password.py](../../scripts/rotate_user_password.py), all 3 skipped authenticated tests and the remaining 7 authenticated screenshots execute with zero code changes.

---

## 3. Verified Live Screenshot Evidence (`docs/phase15/evidence/`)

| Screenshot | Captured Live? | Visual Check Notes |
| --- | --- | --- |
| [dashboard.png](./evidence/dashboard.png) | **YES** (real Edge capture) | Shows `15` events (`0 real · 15 synthetic`), `9` active alerts, `5` open incidents (`1 critical`), `0` RAG docs, **8/8 `HEALTHY` dependencies**, `Autonomous Response: Disabled`, `Response Mode: Simulation Only`, zero secrets. Minor stale label noted: `Current Phase` still displays `Phase 12` from `backend/app/core/config.py:31` and `A/B AI Experiment` displays `PENDING`. |
| [admin_login.png](./evidence/admin_login.png) | **YES** (real Edge capture) | Shows clean `Security & Administration` sign-in form with empty inputs, `Sign in (RBAC enforced)`, zero secrets. |
| `events_explorer.png` | **NOT CAPTURED** *(requires rotated admin credentials)* | Protected by HTTP `401` RBAC gate (verified live in test 4). |
| `alerts.png` | **NOT CAPTURED** *(requires rotated admin credentials)* | Protected by HTTP `401` RBAC gate (verified live in test 4). |
| `incidents.png` | **NOT CAPTURED** *(requires rotated admin credentials)* | Protected by HTTP `401` RBAC gate (verified live in test 4). |
| `ai_analyst.png` | **NOT CAPTURED** *(requires rotated admin credentials)* | Protected by backend `ai:read` RBAC. |
| `ai_model_lab.png` | **NOT CAPTURED** *(requires rotated admin credentials)* | Protected by backend `ai:read` RBAC. |
| `integrations.png` | **NOT CAPTURED** *(requires rotated admin credentials)* | Protected by HTTP `401` RBAC gate (verified live in test 4). |
| `settings.png` | **NOT CAPTURED** *(requires rotated admin credentials)* | Protected by HTTP `401` RBAC gate (verified live in test 4). |

---

## 4. Command to Complete Authenticated Screenshots After Credential Rotation

```powershell
Set-Location frontend
$env:E2E_ADMIN_USER = "p13_admin"
$env:E2E_ADMIN_PASS = "<your_rotated_strong_password>"
npx.cmd playwright test
Remove-Item Env:E2E_ADMIN_USER, Env:E2E_ADMIN_PASS
```
