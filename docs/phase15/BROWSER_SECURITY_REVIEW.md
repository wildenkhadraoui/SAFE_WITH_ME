# SAFE_WITH_ME — Phase 15 Browser & Application Security Review

**Date:** 2026-12-21  
**Scope:** End-to-end authentication, session/token handling, CORS, CSRF, headers, CSP feasibility, uploads, rate limiting, secret redaction, and audit logging.

---

## 1. Security Architecture Review Matrix

| Area | Current Implementation | Findings & Status |
| --- | --- | --- |
| **Token Storage** | `window.sessionStorage` key `safe_with_me_session_token` (`frontend/src/services/api.ts`) | Tab-scoped (cleared on tab close; never persisted in `localStorage`). Readable by JS if XSS occurs — acceptable trade-off **for localhost-only HTTP release**, must migrate before LAN/WAN exposure. |
| **Session Expiration & Revocation** | Opaque 32-byte `secrets.token_urlsafe(32)` stored only as **SHA-256 digest** in `user_sessions`; TTL `480m`; revoked on logout, deactivation, password change (other sessions), and admin password reset (all sessions). | **Verified** (`test_security_phase8.py`). Fixed `AdminPage.tsx` to call `useAuth()` so sidebar session state updates immediately on sign-in/sign-out. |
| **Password Policy & Hashing** | `bcrypt` (cost factor **12**), min 10 / max 128 chars, upper/lower/digit/symbol required, weak-list blocked. | **Verified.** Added `POST /api/v1/auth/change-password`, `POST /api/v1/admin/users/{id}/reset-password`, and interactive `scripts/rotate_user_password.py` with zero plaintext logging. |
| **Authentication & RBAC Enforcement** | Fail-closed `get_current_user` (`401`) and `require_permission` (`403` + `authz.denied` audit log) across protected routers; 4 roles / 22 permissions. | **Verified** via backend tests and browser unauthenticated `401` checks. |
| **CORS Configuration** | Explicit localhost origins in `CORSMiddleware` (`backend/app/main.py:63-70`); production validator rejects wildcard `*`. | **Minor Observation:** `allow_credentials=True` is enabled even though auth currently uses `Authorization: Bearer` headers. With explicit localhost origins this is safe, but remove `allow_credentials=True` unless migrating to cookies. |
| **CSRF Implications** | Bearer token sent in `Authorization` header (never auto-sent by browsers on cross-site requests). | **Low Risk** under current Bearer model. Mandatory CSRF token protection (synchronizer or double-submit) is required **before** any cookie migration. |
| **Security Headers (API)** | `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `X-Permitted-Cross-Domain-Policies: none`, `Cache-Control: no-store` on `/api/*`, validated `X-Request-ID`. | **Verified** (`SecurityHeadersMiddleware`). |
| **Security Headers (Nginx)** | `server_tokens off`, `nosniff`, `DENY`, `no-referrer`, `X-Permitted-Cross-Domain-Policies: none`, `Permissions-Policy: geolocation=(), microphone=(), camera=()`. | **Verified** (`frontend/nginx.conf`). |
| **Content Security Policy (CSP) Feasibility** | Not yet set in `frontend/nginx.conf`. | **Feasible with tuning:** Vite builds emit external JS/CSS bundles under `/assets/`. Recommended starting policy (Report-Only first): `default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self' http://localhost:8000 http://127.0.0.1:8000; frame-ancestors 'none'; base-uri 'self'; form-action 'self'`. Recharts/Tailwind inline styles require `'unsafe-inline'` for `style-src` initially. |
| **File Upload Restrictions** | Allowlist extensions, bounded streaming read (`413` on oversized upload), sanitized filenames, SHA-256 deduplication. | **Verified** (`test_rag.py`, `test_datasets.py`). |
| **Rate Limiting & Lockout** | Sliding-window per-IP login rate limit (`10 / 60s` → `429` + `Retry-After`); account lockout (`5` failures → `15m` → `423`). | **Verified.** In-memory limiter is single-node only; use Redis/reverse-proxy limiting if scaling horizontally. |
| **Secret Redaction & Audit Logging** | `SensitiveDataFilter` scrubs Bearer tokens, passwords, API keys, and DB URIs; `audit_logs` records actor/action/resource/outcome without secrets. | **Verified** (`0` secret hits in live `audit_logs`; unit tests pass). |

---

## 2. Decision: `sessionStorage` Bearer Token vs `HttpOnly` Cookie Migration

**Decision:** Retain `sessionStorage` Bearer tokens for the localhost-first release candidate.

Migrating to cookies without HTTPS and CSRF would *weaken* security on plain `http://127.0.0.1:3000` (strict browsers reject or ignore `Secure` cookies over HTTP, and auto-attached cookies introduce CSRF risk).

### Required Design Before Remote / HTTPS Deployment
1. **TLS 1.2+/1.3** termination at reverse proxy (Caddy/Nginx/Traefik).
2. **Cookies:** `HttpOnly; Secure; SameSite=Strict; Path=/api/v1`.
3. **CSRF Protection:** Synchronizer token or double-submit signed CSRF cookie + header (`X-CSRF-Token`) enforced on `POST`/`PUT`/`PATCH`/`DELETE`.
4. **CORS:** Exact HTTPS origin allowlist with `allow_credentials=True`.
5. **CSP:** Enforce `Content-Security-Policy` (promote from `Report-Only` after testing Recharts/Tailwind).
6. **Frontend/Backend Tests:** Update `apiFetch()`, `AuthContext`, and all 67+ backend / 11+ frontend / Playwright E2E tests together in one planned security milestone.

---

## 3. Issues Discovered & Fixed in Phase 15

1. **`AdminPage.tsx` AuthContext Desync (Fixed):** `AdminPage` previously wrote tokens directly to `sessionStorage` without calling `useAuth().signIn()` / `signOut()`, leaving the sidebar showing unauthenticated state until reload. Fixed to delegate directly to `useAuth()`.
2. **Missing Password Change / Reset Endpoints (Fixed):** Added `POST /api/v1/auth/change-password`, `POST /api/v1/admin/users/{id}/reset-password`, and interactive `scripts/rotate_user_password.py` with full session revocation and audit logging.
3. **`.github/workflows/ci.yml` Invalid YAML (Fixed):** Line 39 (`DATABASE_URL: sqlite:///:memory:`) failed strict YAML parsing due to unquoted `:memory:`; fixed by quoting `"sqlite:///:memory:"`.
