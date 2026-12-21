# SAFE_WITH_ME — Troubleshooting Guide

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| `failed to connect to the docker API` | Docker Desktop stopped | Launch **Docker Desktop** from Windows Start Menu; wait until `docker info` succeeds |
| `running scripts is disabled on this system` | PowerShell execution policy | Run with `powershell.exe -ExecutionPolicy Bypass -File scripts\<name>.ps1` |
| Port `3000`, `8000`, or `5432` already in use | Local service conflict | Stop conflicting process or adjust host port in `.env` (`POSTGRES_PORT`) |
| `postgresql: unavailable` | Container still starting or bad password | Check `docker logs safe_with_me_db` and verify `.env` `POSTGRES_PASSWORD` |
| `ollama: unavailable` | Ollama service stopped on host | Start Ollama (`ollama serve`) and confirm `http://127.0.0.1:11434/api/tags` |
| `ai_model: unavailable` | `qwen2.5:1.5b` not pulled | Run `ollama list` to check; if missing on a fresh machine, run `ollama pull qwen2.5:1.5b` |
| `embedding_model` slow first startup | First ONNX model download | Cached in persistent `onnx_cache` volume (~80 MB); subsequent restarts reuse cache |
| `alembic` migration mismatch | Pending revision on upgraded DB | Inspect `docker exec safe_with_me_backend alembic current`; run `alembic upgrade head` (never downgrade/reset without backup) |
| Frontend cannot reach API | Stale `VITE_API_BASE_URL` or backend down | Check `http://127.0.0.1:8000/api/v1/health` and rebuild frontend if `VITE_API_BASE_URL` changed |
| Playwright skips 3 tests | `E2E_ADMIN_USER`/`E2E_ADMIN_PASS` unset | Expected fail-safe; rotate `p13_admin` and pass creds via env vars |
