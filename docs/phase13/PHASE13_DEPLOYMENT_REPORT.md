# SAFE_WITH_ME — Phase 13 Deployment Report

**Date:** 2026-12-21  
**Stack:** Docker Compose v5.8.1 · Docker Engine 29.10.2 · Windows 11 Pro

## 1. Deployed Containers (all bound strictly to `127.0.0.1`)

| Container | Image | Port Binding | Health |
| --- | --- | --- | --- |
| `safe_with_me_db` | `postgres:16-alpine` | `127.0.0.1:5432->5432/tcp` | **healthy** |
| `safe_with_me_backend` | `safewithme-backend` | `127.0.0.1:8000->8000/tcp` | **healthy** |
| `safe_with_me_frontend` | `safewithme-frontend` | `127.0.0.1:3000->80/tcp` | **healthy** |

## 2. Persistent Volumes

- `safewithme_postgres_data` → `/var/lib/postgresql/data` *(existing volume preserved untouched)*
- `safewithme_chroma_data` → `/app/chroma_db`
- `safewithme_dataset_data` → `/app/data/datasets`
- `safewithme_uploads_data` → `/app/uploads/knowledge_base`
- `safewithme_onnx_cache` → `/home/safewithme/.cache/chroma` *(added in Phase 13 to persist 83 MB ONNX model across container rebuilds)*
- Read-only bind mounts: `./docs:/app/docs:ro`, `./training:/app/training:ro`, `./knowledge-base:/app/knowledge-base:ro`

## 3. Operational Issues Found & Fixed During Deployment

1. **Missing container read-only mounts:** Added `./docs`, `./training`, and `./knowledge-base` `:ro` mounts plus container-safe `_repo_root()` / `default_eval_dataset_path()` resolution in `backend/app/ai_eval/{phase12,service,dataset}.py`.
2. **Non-root named-volume ownership (`code 14` on ChromaDB + unwritable storage dirs):** Docker created new named volumes owned by `root:root`. Fixed permissions on the running volumes (`chown -R safewithme:safewithme`) and updated `backend/Dockerfile` to pre-create and `chown` all 3 directories. All 8/8 dependencies now report **`healthy`**.
3. **Uncached ONNX embedding model inside container:** First `/rag/documents/upload` timed out at 54% download. Added persistent `onnx_cache` volume to `docker-compose.yml` and seeded it from the host cache (`C:\Users\user\.cache\chroma\onnx_models\all-MiniLM-L6-v2`).

## 4. Database & Restart Recovery

- **Alembic revision:** `0008_phase10_incidents_response (head)` — **22 tables, 10 foreign keys, 132 indexes**.
- **Pre-Phase-13 records preserved:** `security_events=9`, `alerts=6`, `correlated_incidents=3`, `audit_logs=13`.
- **Backend restart recovery (`docker compose restart backend`):** Recovered to HTTP `200 ok` in **`6,054 ms`**.
- **Frontend HTTP check (`http://127.0.0.1:3000/`):** `200 OK`, `Server: nginx` (version hidden), `X-Frame-Options: DENY`.
