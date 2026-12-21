# SAFE_WITH_ME — Phase 11 Defensive Security Review

> **Important:** This review documents observed security posture, applied mitigations, and remaining risks. It does **not** claim the application is completely immune to compromise.

## 1. Findings & Remediation Matrix

| ID | Severity | Component | Finding | Remediation Status |
| --- | --- | --- | --- | --- |
| **F-01** | **High** | `scripts/backup_postgres.ps1` | PowerShell 5.1 `>` redirection writes UTF-16LE SQL dumps, risking silent restore failure on Linux PostgreSQL. | **Remediated** — switched to `pg_dump --encoding=UTF8 -f` + `docker cp` + SHA-256 `manifest.json` verification. |
| **F-02** | **High** | `backend/app/core/config.py` | Production startup previously allowed `APP_DEBUG=true`, placeholder `SECRET_KEY`/`DATABASE_URL`, wildcard CORS, or `ENABLE_AUTONOMOUS_RESPONSE=true`. | **Remediated** — added `validate_production_readiness()` invoked in `lifespan`, failing fast on unsafe production config. |
| **F-03** | **Medium** | `backend/app/core/logging.py` | Logs lacked request correlation IDs and automated credential/token redaction. | **Remediated** — added `SensitiveDataFilter`, `RequestContextFilter`, `JsonLogFormatter`, and `RequestLoggingMiddleware`. |
| **F-04** | **Medium** | `backend/app/api/health.py` | `/health/ready` returned raw DB exception class string even in `production`; no cached multi-dependency health probe. | **Remediated** — returns generic `"Database unavailable"` in production and added cached `GET /api/v1/health/dependencies`. |
| **F-05** | **Medium** | `backend/app/main.py` | Swagger/ReDoc docs exposed unconditionally regardless of `APP_ENV`. | **Remediated** — disabled `/docs`, `/redoc`, and OpenAPI JSON automatically when `APP_ENV=production` or `ENABLE_API_DOCS=false`. |
| **F-06** | **Low** | `frontend/nginx.conf` | Missing `server_tokens off`, `X-Permitted-Cross-Domain-Policies`, and `Permissions-Policy`. | **Remediated** — hardened Nginx headers and switched `Referrer-Policy` to `no-referrer`. |
| **F-07** | **Low** | `.gitignore` | Backup directories (`backups/`, `*.sql`, `*.sha256`) were not explicitly ignored. | **Remediated** — added backup exclusions to `.gitignore`. |
| **F-08** | **Low** | `backend/app/database/session.py` | PostgreSQL connections lacked an explicit `connect_timeout`, slowing failure recovery on offline DB. | **Remediated** — added `connect_timeout=3` for PostgreSQL URLs. |
| **F-09** | **Medium** | Auth token storage (`frontend`) | Session token stored in `sessionStorage` rather than `HttpOnly; Secure; SameSite=Strict` cookie (acceptable for localhost dev; XSS-sensitive on shared hosts). | **Accepted / Documented** — requires HTTPS reverse proxy + CSRF protection before remote multi-user hosting. |
| **F-10** | **Medium** | Workspace VCS | Directory is not initialized as a Git repository (`fatal: not a git repository`), limiting automated history/diff auditing. | **Open (User Action)** — initialize Git repository if desired; ensure `.env` and `backups/` remain ignored. |
| **F-11** | **Low** | `backend/app/api/operations.py` | Unconfigured Wazuh hint text mentions env var names (`WAZUH_API_URL`, `WAZUH_API_USER`, `WAZUH_API_PASSWORD`) without any values. | **Accepted (Informational)** — zero credential values are ever returned. |

## 2. Automated Defensive Audits Performed

- **Frontend dependency audit (`npm audit --omit=dev`):** `0 vulnerabilities`.
- **Hardcoded secret pattern scan** (Google `AIza...`, OpenAI `sk-...`, GitHub `ghp_...`, AWS `AKIA...`): **0 matches**; `.env` not present in workspace.
- **Unsafe command execution scan (`subprocess.`, `os.system(`, `eval(`, `exec(` in `backend/app/`):** **0 matches**.
- **Controlled response invariant:** `ENABLE_AUTONOMOUS_RESPONSE=false`, `RESPONSE_SIMULATION_MODE=true`, all `ResponseAction` rows forced `SIMULATED`.
- **Export safety:** CWE-1236 CSV formula sanitization verified in both dataset and incident exports.
- **Backend RBAC:** All protected endpoints enforce server-side `require_permission(...)` (verified in Phase 8, Phase 9 E2E, and Phase 10 tests).
