# SAFE_WITH_ME — Authentication & Role-Based Access Control (RBAC)

**Phase:** Phase 8 — Security Hardening, Authentication & Operational Readiness  
**Backend Modules:** `backend/app/models/auth.py`, `backend/app/security/`, `backend/app/api/auth.py`, `backend/app/api/admin.py`  
**Migration:** `0007_phase8_auth_rbac` (`users`, `user_sessions`)

---

## 1. Authentication Architecture

- **Password hashing:** `bcrypt` (cost factor `12`, random salt per user) via `backend/app/security/passwords.py`. Plaintext passwords are never stored, logged, or returned.
- **Password policy:** 10–128 characters, at least one uppercase letter, one lowercase letter, one digit, one special character, and rejected against common weak passwords.
- **Opaque server-side sessions:** Cryptographically random 256-bit tokens (`secrets.token_urlsafe(32)`). Only the **SHA-256 digest** is persisted in `user_sessions.token_hash`.
- **Expiration & revocation:** Default TTL `480` minutes (`SESSION_TTL_MINUTES`). Logging out, admin session revocation, or account deactivation immediately revokes the session server-side.
- **Controlled registration:** The first account created when `ALLOW_FIRST_USER_BOOTSTRAP_ADMIN=true` becomes an approved `admin` bootstrap user. Every subsequent account starts as `role="viewer"`, `is_approved=false` and cannot log in until approved by an administrator (`HTTP 403`).
- **Brute-force protection:**
  - Sliding-window per-IP login rate limit (`LOGIN_RATE_LIMIT_MAX=10` per `LOGIN_RATE_LIMIT_WINDOW_SECONDS=60` → `HTTP 429` with `Retry-After`).
  - Per-account lockout (`ACCOUNT_LOCKOUT_THRESHOLD=5` consecutive failures → locked for `ACCOUNT_LOCKOUT_MINUTES=15` → `HTTP 423`).
- **Frontend token storage:** Stored in `window.sessionStorage` (cleared when tab closes or on sign-out) rather than persistent `localStorage`.

> **Honest note:** `bcrypt` (cost=12) was chosen instead of `argon2-cffi` because `bcrypt 5.1.0` was already installed in the verified virtual environment with zero new native build dependencies. `Argon2id` can be adopted in a future hardening pass without changing the `password_hash` column schema.

---

## 2. Role & Permission Matrix (Backend-Enforced)

All endpoints fail closed (`HTTP 401` if unauthenticated, `HTTP 403` if missing permission, audited as `authz.denied`).

| Permission | Administrator (`admin`) | Security Engineer (`security_engineer`) | SOC Analyst (`soc_analyst`) | Viewer (`viewer`) |
|---|:---:|:---:|:---:|:---:|
| `users:manage` | Yes | — | — | — |
| `audit:read` | Yes | — | — | — |
| `system:configure` | Yes | — | — | — |
| `system:read` | Yes | Yes | Yes | Yes |
| `agents:read` | Yes | Yes | Yes | Yes |
| `agents:manage` | Yes | Yes | — | — |
| `events:read` | Yes | Yes | Yes | Yes |
| `events:ingest` | Yes | Yes | — | — |
| `rules:read` | Yes | Yes | Yes | Yes |
| `rules:manage` | Yes | Yes | — | — |
| `alerts:read` | Yes | Yes | Yes | Yes |
| `alerts:investigate` | Yes | Yes | Yes | — |
| `incidents:read` | Yes | Yes | Yes | Yes |
| `incidents:manage` | Yes | Yes | Yes | — |
| `threat_intel:read` | Yes | Yes | Yes | Yes |
| `threat_intel:manage` | Yes | Yes | Yes | — |
| `datasets:read` | Yes | Yes | Yes | Yes |
| `datasets:manage` | Yes | Yes | — | — |
| `ai:read` | Yes | Yes | Yes | Yes |
| `ai:use` | Yes | Yes | Yes | — |
| `knowledge_base:read` | Yes | Yes | Yes | Yes |
| `knowledge_base:manage` | Yes | Yes | — | — |

## 3. Anti-Lockout Safeguards

- Administrators cannot remove their own `admin` role (`HTTP 400`).
- Administrators cannot deactivate their own active account (`HTTP 400`).
- Deactivating any other user immediately marks all of their active `user_sessions` as revoked.
