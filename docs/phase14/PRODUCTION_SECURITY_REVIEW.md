# SAFE_WITH_ME — Phase 14 Production Security Review

**Date:** 2026-12-21  
**Scope:** Full defensive security posture, token-storage trade-off analysis, and container hardening.

---

## 1. Security Controls Matrix

| Control | Implementation | Status |
| --- | --- | --- |
| Strong Secrets & Startup Gate | `Settings.validate_production_readiness()` blocks `APP_ENV=production` on debug mode, short/placeholder `SECRET_KEY`, placeholder DB password, wildcard CORS, or autonomous response | **Active** |
| API Docs Gating | `/docs`, `/redoc`, and `openapi.json` disabled automatically in `APP_ENV=production` or `ENABLE_API_DOCS=false` | **Active** |
| Security Headers (API) | `nosniff`, `DENY`, `no-referrer`, `X-Permitted-Cross-Domain-Policies: none`, `Cache-Control: no-store`, validated `X-Request-ID` | **Active** |
| Security Headers (Nginx) | `server_tokens off`, `nosniff`, `DENY`, `no-referrer`, `Permissions-Policy` | **Active** |
| Localhost Binding | All 3 Docker ports bound strictly to `127.0.0.1` (`5432`, `8000`, `3000`) | **Active** |
| Non-Root Container | `USER safewithme` in `backend/Dockerfile` with pre-owned named volumes | **Active** |
| Log Redaction | `SensitiveDataFilter` scrubs Bearer tokens, passwords, API keys, and PG URI credentials | **Active** |
| Upload & Path Protection | Extension allowlist, bounded streaming read (`413` over limit), filename sanitization, SHA-256 dedup | **Active** |
| Export Safety | CWE-1236 formula neutralization (`sanitize_csv_cell`) on dataset, incident, SOC, and AI experiment CSV exports | **Active** |
| AI / RAG Defenses | Compact v2 prompt, `<untrusted_*>` delimiters, 34-pattern injection detector, deleted-doc stale-vector removal, citation & MITRE validation | **Active** |
| Autonomous Response | Hard-disabled (`ENABLE_AUTONOMOUS_RESPONSE=false`, `RESPONSE_SIMULATION_MODE=true`); all actions `SIMULATED` | **Active** |

## 2. Evaluation: `sessionStorage` Bearer Token vs `HttpOnly` Cookies

**Decision: Retain `sessionStorage` Bearer tokens for the localhost-first release candidate; DO NOT migrate blindly.**

- **Why:**
  - `HttpOnly; Secure; SameSite=Strict` cookies require HTTPS (`Secure` flag is ignored or rejected on plain HTTP origins in strict browsers) plus a complete CSRF double-submit or synchronizer-token mechanism across every mutating FastAPI endpoint and existing API test (`66` backend tests + `11` frontend tests).
  - Current `sessionStorage` tokens are **scoped per browser tab** (cleared on tab close, never persisted to `localStorage`), immune to classic cross-site CSRF, hashed with SHA-256 server-side, and revoked immediately on logout or deactivation.
  - **Known Trade-off:** `sessionStorage` is readable by injected JavaScript (XSS). Therefore, before exposing SAFE_WITH_ME over a LAN/WAN:
    1. Terminate TLS 1.2+/1.3 at a reverse proxy (Caddy/Nginx/Traefik).
    2. Add `Content-Security-Policy` (`default-src 'self'`).
    3. Migrate session issuance to `HttpOnly; Secure; SameSite=Strict` cookies with CSRF token verification on `POST`/`PATCH`/`PUT`/`DELETE`.

## 3. Honest Limitation Statement

Automated audits (`npm audit: 0 vulnerabilities`, `pip check: clean`, zero hardcoded cloud API keys, zero `subprocess`/`os.system`/`eval`/`exec` in `backend/app/`) do **not** guarantee immunity from unknown vulnerabilities or obfuscated prompt injections.
