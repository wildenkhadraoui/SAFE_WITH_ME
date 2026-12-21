# SAFE_WITH_ME — Configuration Guide

All settings are loaded from environment variables (or `.env`, gitignored) via `backend/app/core/config.py`. Never place real credentials in `.env.example` or Git.

| Variable | Default | Purpose |
| --- | --- | --- |
| `APP_ENV` | `development` | `development` \| `testing` \| `staging` \| `production` (triggers readiness gate) |
| `APP_DEBUG` | `false` | Must remain `false` in production |
| `ENABLE_API_DOCS` | `true` | Automatically disabled when `APP_ENV=production` |
| `SECRET_KEY` | dev placeholder | Required random ≥32 chars in production |
| `DATABASE_URL` | `postgresql+psycopg://...` | Primary PostgreSQL 16 DSN |
| `CORS_ORIGINS` | localhost ports `5173`/`3000` | Comma-separated origin allowlist (no `*` in production) |
| `ENABLE_AUTONOMOUS_RESPONSE` | `false` | **Must remain `false`** |
| `RESPONSE_SIMULATION_MODE` | `true` | Keeps response execution strictly `SIMULATED` |
| `OLLAMA_BASE_URL` | `http://localhost:11434` (`http://host.docker.internal:11434` in Docker) | Local Ollama API endpoint |
| `BASE_MODEL_NAME` | `qwen2.5:1.5b` | Active local LLM |
| `RAG_HYBRID_ALPHA` | `0.50` | Semantic vs lexical fusion weight |
| `RAG_TOP_K` | `3` | Retrieved chunk count |
| `RAG_RERANK_ENABLED` | `true` | Deterministic MITRE/header reranker |
| `EMBEDDING_DEVICE` | `cpu` | Keeps GPU VRAM free for Ollama |
| `SESSION_TTL_MINUTES` | `480` | Opaque Bearer session lifetime |
| `LOGIN_RATE_LIMIT_MAX` / `WINDOW_SECONDS` | `10` / `60` | Sliding-window login throttle |
| `ACCOUNT_LOCKOUT_THRESHOLD` / `MINUTES` | `5` / `15` | Account brute-force lockout |
| `VIRUSTOTAL_API_KEY` / `ABUSEIPDB_API_KEY` / `OTX_API_KEY` | `""` | Optional server-side TI keys (never exposed to frontend) |
