# SAFE_WITH_ME — Phase 13 Environment Audit

**Date:** 2026-12-21  
**Host:** Windows 11 Pro · 31.71 GiB RAM · RTX 3050 6 GB Laptop GPU · **210.57 GiB free disk**

## 1. Component Status Before Phase 13 Actions

| Component | Observed State | Operational Issue Identified |
| --- | --- | --- |
| Docker CLI / Compose | Docker `29.10.2`, Compose `v5.8.1` | Installed and valid |
| Docker Desktop Daemon | **Stopped** (`npipe:////./pipe/dockerDesktopLinuxEngine` not found) | Must launch Docker Desktop safely |
| PostgreSQL Volume | `safewithme_postgres_data` (verified in prior report: 9 events, 6 alerts, 3 correlated incidents, 13 audit logs) | Must preserve untouched — never recreate |
| Ollama Local AI | `0.40.25` running at `localhost:11434`, `qwen2.5:1.5b` (986 MB, `Q4_K_M`) | Healthy; no new models to download |
| Existing Backups | `backups\safe_with_me_backup_20261221_012226` | Present and preserved (never overwrite) |
| `docker-compose.yml` / `backend` container paths | `docs/`, `training/`, `knowledge-base/` were NOT mounted into `/app/` | **Fixed:** Added read-only mounts (`:ro`) + container-safe `_repo_root()` fallback in `ai_eval/{phase12,service,dataset}.py` |
| Backend `uploads` / `datasets` dirs | Not yet created under `backend/` (reported `degraded`) | Will be mounted/created cleanly inside Docker volumes |
| Live Users Table | Previously `0` rows | Will validate first-user bootstrap admin flow through the API/UI |
