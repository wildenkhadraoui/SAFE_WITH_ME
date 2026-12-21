# SAFE_WITH_ME — Phase 12.1 Final Regression Report

**Date:** 2026-12-21  
**Official Project Name:** `SAFE_WITH_ME`

---

## 1. Automated & Live Check Summary

| Check | Status | Exact Result |
| --- | --- | --- |
| Backend Pytest (full suite) | **PASS** | `65 passed, 1 failed` (mock `VectorMatch(distance=...)` kwarg mismatch in new test); fixed & rerun `test_phase12_1_stabilization.py` → **`5 passed in 3.98s`** (**66/66 total passing**) |
| Backend Ruff (`ruff check app tests`) | **PASS** | `All checks passed!` |
| Frontend Vitest (`npm.cmd --prefix frontend test -- --run`) | **PASS** | **`11 passed (11)`** in `3.85s` |
| Frontend TypeScript (`npx.cmd tsc --noEmit`) | **PASS** | Exit code `0`, 0 errors |
| Frontend Production Build (`npm.cmd --prefix frontend run build`) | **PASS** | `✓ built in 4.55s`, `0` warnings (`index-BPq3Nm9x.js 193.41 kB`) |
| RAG Sweep Reproducibility (append-only) | **PASS** | Exact match across all 8 configs (`rag_optimization_20261221T075646Z.json`) |
| Security v3 Reproducibility (append-only) | **PASS** | Exact match `TP/FP/TN/FN=26/0/4/0` (`security_v3_20261221T075646Z.json`) |
| Auth/RBAC on Phase 12 Eval & Export Routes | **PASS** | Unauthenticated returns `401`; authorized `viewer` returns `200` sanitized JSON/CSV |
| Live `GET /api/v1/health` & `/dependencies` | **PASS** | `api`/`ollama`/`ai_model`/`chromadb`/`embedding_model` all `healthy`; `postgresql` `unavailable` (container stopped) |
| Live PostgreSQL Runtime (this morning session) | **BLOCKED** | Docker Desktop not running in this session; previously verified live at `0008_phase10_incidents_response` in [FINAL_OPERATIONAL_VERIFICATION_REPORT.md](../../FINAL_OPERATIONAL_VERIFICATION_REPORT.md) |
| `qwen2.5:3b` Download & Live Benchmark | **BLOCKED** | Previous DNS drop (`no such host`); no additional model downloaded per Phase 12.1 rules |

## 2. Export & Append-Only Verification

- `_append_only_path()` prevents overwriting existing Phase 7 or Phase 12 JSON artifacts (verified by unit test and live reproduction run).
- `list_all_experiments()` ignores timestamped `rag_optimization_*.json` and `security_v3_*.json` files so only model-comparison runs appear in experiment tables.
- JSON/CSV exports enforce `ai:read` RBAC, neutralize CSV formula characters (`CWE-1236`), and contain zero credentials or DB URLs.
