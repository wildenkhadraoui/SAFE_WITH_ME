# SAFE_WITH_ME — Phase 14 Release Engineering Report

**Date:** 2026-12-21  
**Target:** Reproducible localhost-first 3-container Docker Compose release candidate (`SAFE_WITH_ME v0.1.0`)

---

## 1. Repeatable Lifecycle Scripts Created

| Script | Purpose | Safety & Exit-Code Behavior | Live Result |
| --- | --- | --- | --- |
| [preflight_check.ps1](../../scripts/preflight_check.ps1) | Validates disk space (≥10 GiB), Python venv, Node/`npm.cmd`, Docker Engine, Compose config, Ollama `qwen2.5:1.5b`, `.git` secret hygiene, required files | Never prints secrets; returns `0` pass / `1` fail | **PASS** (`0` failures; `207.7 GiB` free, Engine `29.10.2`) |
| [start_stack.ps1](../../scripts/start_stack.ps1) | Starts `db`, `backend`, `frontend` (optional `-Build`), waits for all 3 containers to report `(healthy)` | Validates daemon + Compose first; never recreates volumes | **PASS** (`START_STACK_EXIT=0`, all 3 healthy in `21 s`) |
| [stop_stack.ps1](../../scripts/stop_stack.ps1) | Cleanly stops containers via `docker compose stop` | **Always preserves** all persistent named volumes | **PASS** (`STOP_EXIT=0`) |
| [verify_stack_health.ps1](../../scripts/verify_stack_health.ps1) | Probes `/health`, `/health/ready`, `/health/dependencies` (all 8 deps), and frontend HTTP `200` + `X-Frame-Options: DENY` | Returns non-zero if any required check fails or dependency is `unavailable` | **PASS** (`8/8` dependencies `healthy`, `Server: nginx`) |
| [run_regression.ps1](../../scripts/run_regression.ps1) | Runs Ruff, `pip check`, Pytest, Vitest, TypeScript, Vite build, `npm audit --omit=dev`, Compose config | Fails fast on summary count with meaningful exit code | **Verified** *(see Final Regression Results)* |

## 2. Full Stop & Restart Recovery Verification

Executed live against the deployed stack (`task-1828`):
1. **Pre-stop DB snapshot:** `0008_phase10_incidents_response`, `security_events=15`, `alerts=9`, `correlated_incidents=5`, `incident_cases=5`, `incident_activities=13`, `response_actions=1`, `audit_logs=55`, `users=4` (`0` lockouts, `0` secrets in `audit_logs`).
2. **Stop (`scripts\stop_stack.ps1`):** `STOP_EXIT=0` — all 3 containers stopped; all 5 persistent volumes preserved (`postgres_data`, `chroma_data`, `dataset_data`, `uploads_data`, `onnx_cache`).
3. **Restart (`scripts\start_stack.ps1`):** `RESTART_EXIT=0` — all 3 containers healthy (`db` 39 s, `backend` 28 s, `frontend` 22 s).
4. **Post-restart Health (`scripts\verify_stack_health.ps1`):** `POST_RESTART_HEALTH_EXIT=0` — **8/8 dependencies `healthy`**, including `chromadb` and `embedding_model` with **persistent ONNX cache (`80M` owned by `safewithme:safewithme`)** intact (no re-download required).

## 3. Reproducibility Checks

- **Python dependencies:** `backend/requirements.txt` & `backend/requirements-dev.txt` verified consistent (`pip check`: `No broken requirements found.`).
- **Frontend dependencies:** `frontend/package-lock.json` enables deterministic `npm ci` in both Docker and GitHub Actions CI.
- **Database backups:** Timestamped UTF-8 backup + SHA-256 `manifest.json` + isolated restore drill verified in Phases 11 and 13; all prior backups preserved untouched.
- **Git hygiene:** `.env`, `backups/`, `data/datasets/`, `backend/chroma_db/`, `backend/uploads/`, and `*.sql` excluded in `.gitignore`. No commits or pushes performed.
