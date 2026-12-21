# SAFE_WITH_ME — Deployment Guide (Windows & Docker Compose)

## 1. Local Development Startup (Windows PowerShell)

### Prerequisites
- Python `3.11+` (`backend\.venv` pre-created)
- Node.js + npm (`npm.cmd` in PowerShell)
- Ollama running locally at `http://localhost:11434` with `qwen2.5:1.5b`
- Docker Desktop (for PostgreSQL 16)

### Step-by-Step Local Launch
```powershell
# 1. Start PostgreSQL and apply migrations
docker compose up -d db
Push-Location backend
.\.venv\Scripts\alembic.exe upgrade head
Pop-Location

# 2. Start FastAPI backend (bound to 127.0.0.1)
Push-Location backend
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000 --reload
Pop-Location

# 3. Start React frontend (new PowerShell window)
npm.cmd --prefix frontend run dev
```

Open:
- Frontend UI: `http://localhost:5173`
- Backend API & OpenAPI: `http://127.0.0.1:8000/docs`
- First registered user on **Administration** becomes bootstrap `admin` (when `ALLOW_FIRST_USER_BOOTSTRAP_ADMIN=true`).

## 2. Containerized Local Stack (`docker-compose.yml`)

All published ports are bound strictly to **`127.0.0.1`** by default:
- `db`: `postgres:16-alpine` (`127.0.0.1:5432`, volume `postgres_data`, `pg_isready` healthcheck)
- `backend`: FastAPI (`127.0.0.1:8000`, `host.docker.internal:11434` for host Ollama, volumes `chroma_data`, `dataset_data`, `uploads_data`, `RAG_HYBRID_ALPHA=0.50`, `/api/v1/health` healthcheck)
- `frontend`: Nginx production build (`127.0.0.1:3000`, waits for healthy backend)

```powershell
Copy-Item .env.example .env
# Edit .env: set strong POSTGRES_PASSWORD and SECRET_KEY
docker compose up --build -d
```

## 3. Token Storage & Remote Deployment Requirements

- **Current bearer token storage:** Frontend stores the opaque 256-bit session token in `window.sessionStorage` (cleared automatically on tab close or sign-out) and attaches it via centralized `apiFetch()`. Using `sessionStorage` avoids cross-tab persistence, though an XSS vulnerability could still read it — future remote deployments should migrate to `HttpOnly; Secure; SameSite=Strict` cookies with CSRF protection.
- **Before any non-localhost deployment:**
  1. Terminate **TLS/HTTPS** at a reverse proxy (Nginx / Caddy / Traefik) with HSTS and strict CSP.
  2. Never expose PostgreSQL (`5432`) or Ollama (`11434`) outside the private host/Docker network.
  3. Set `ALLOW_FIRST_USER_BOOTSTRAP_ADMIN=false` after initial admin creation.
  4. Replace the in-memory login rate limiter with Redis or reverse-proxy rate limiting for multi-worker setups.
