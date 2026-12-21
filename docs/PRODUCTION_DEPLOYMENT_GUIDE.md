# SAFE_WITH_ME — Production Deployment Guide (Windows PowerShell)

> **Security Posture:** SAFE_WITH_ME is designed for localhost-first defensive deployment (`127.0.0.1` bindings by default). Before exposing the application over a LAN or remote network, place it behind an HTTPS reverse proxy (TLS 1.2+/1.3), disable Swagger/ReDoc (`ENABLE_API_DOCS=false`), set `APP_ENV=production`, and review [SECURITY_REVIEW_PHASE11.md](SECURITY_REVIEW_PHASE11.md).

## 1. Prerequisites

- Windows 10/11 Pro (PowerShell 5.1+ or PowerShell 7)
- Python 3.11 (`backend\.venv`)
- Node.js 22+ & npm (`npm.cmd`)
- Docker Desktop (WSL2 backend) for containerized PostgreSQL/stack
- Ollama running locally on `http://localhost:11434` with `qwen2.5:1.5b`

## 2. Environment Setup

```powershell
Copy-Item .env.example .env
# Generate a strong random SECRET_KEY (48 bytes URL-safe):
backend\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```

Update `.env`:
- Set `SECRET_KEY` (≥ 32 random chars) and a unique `POSTGRES_PASSWORD`.
- Keep `ENABLE_AUTONOMOUS_RESPONSE=false` and `RESPONSE_SIMULATION_MODE=true`.
- Keep `APP_DEBUG=false`.
- For production deployments, set `APP_ENV=production`, `LOG_FORMAT=json`, `ENABLE_API_DOCS=false`, and restrict `CORS_ORIGINS` to your exact HTTPS origins (never `*`).

The FastAPI `lifespan` startup hook runs `Settings.validate_production_readiness()` and refuses to boot in `APP_ENV=production` if placeholder credentials, debug mode, wildcard CORS, or autonomous response are enabled.

## 3. Starting Docker Desktop & PostgreSQL

```powershell
# Start Docker Desktop first, then verify:
docker info --format '{{.ServerVersion}}'
docker compose config -q
docker compose up -d db
```

**Troubleshooting Docker Desktop on Windows:**
- `open //./pipe/dockerDesktopLinuxEngine: The system cannot find the file specified` → Docker Desktop is not running. Launch Docker Desktop from the Start Menu and wait until the engine status turns green.
- Port `5432` already in use → set `POSTGRES_PORT=5433` in `.env` and update `DATABASE_URL`.

## 4. Applying Alembic Migrations (`0001` → `0008`)

```powershell
Push-Location backend
.\.venv\Scripts\python.exe -m alembic current
.\.venv\Scripts\python.exe -m alembic upgrade head
Pop-Location
```

Expected head: `0008_phase10_incidents_response` (22 tables).

Offline DDL preview (does not require PostgreSQL):

```powershell
Push-Location backend
.\.venv\Scripts\python.exe -m alembic upgrade head --sql | Select-Object -Last 40
Pop-Location
```

## 5. Verifying Ollama & Local Model

```powershell
ollama list
# Verify qwen2.5:1.5b is present (do not re-download if already installed):
Invoke-RestMethod http://localhost:11434/api/tags
```

## 6. Running Services Locally (Host Dev) vs Full Stack (Docker Compose)

### Option A — Full Docker Compose Stack (all ports bound to `127.0.0.1`)

```powershell
docker compose up -d --build
```

Services:
- PostgreSQL 16 (`127.0.0.1:5432`, persistent volume `postgres_data`)
- FastAPI backend (`127.0.0.1:8000`, persistent volumes `chroma_data`, `dataset_data`, `uploads_data`, `json-file` log rotation)
- React/Nginx frontend (`127.0.0.1:3000`, `server_tokens off`, security headers)

### Option B — Host Dev Servers

```powershell
# Terminal 1 — Backend
Push-Location backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
Pop-Location

# Terminal 2 — Frontend
npm.cmd --prefix frontend run dev
```

## 7. Health Verification

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health/ready
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health/dependencies
```
