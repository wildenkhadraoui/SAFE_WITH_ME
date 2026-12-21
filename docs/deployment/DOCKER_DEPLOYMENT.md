# SAFE_WITH_ME — Docker Deployment Guide

See also historical deployment context in [DEPLOYMENT_GUIDE.md](../DEPLOYMENT_GUIDE.md) and [PRODUCTION_DEPLOYMENT_GUIDE.md](../PRODUCTION_DEPLOYMENT_GUIDE.md).

## Services & Localhost Bindings

| Container | Image | Port (Host → Container) | Persistent Volumes |
| --- | --- | --- | --- |
| `safe_with_me_db` | `postgres:16-alpine` | `127.0.0.1:5432 → 5432` | `postgres_data` |
| `safe_with_me_backend` | `./backend/Dockerfile` (`safewithme`) | `127.0.0.1:8000 → 8000` | `chroma_data`, `dataset_data`, `uploads_data`, `onnx_cache` (+ `:ro` mounts for `docs`, `training`, `knowledge-base`) |
| `safe_with_me_frontend` | `./frontend/Dockerfile` (`nginx:1.27-alpine`) | `127.0.0.1:3000 → 80` | *(stateless SPA)* |

## Lifecycle Commands

```powershell
# Start (preserves all volumes)
powershell.exe -ExecutionPolicy Bypass -File scripts\start_stack.ps1

# Rebuild & start
powershell.exe -ExecutionPolicy Bypass -File scripts\start_stack.ps1 -Build

# Verify all 8 dependencies + Nginx headers
powershell.exe -ExecutionPolicy Bypass -File scripts\verify_stack_health.ps1

# Stop cleanly WITHOUT removing persistent data volumes
powershell.exe -ExecutionPolicy Bypass -File scripts\stop_stack.ps1

# Check Alembic migrations inside running backend
docker exec safe_with_me_backend alembic current
```

> **Never** run `docker compose down -v` unless you explicitly intend to destroy the PostgreSQL database and all persistent volumes.
