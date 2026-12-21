# SAFE_WITH_ME — Phase 14 Account & Credential Security Report

**Date:** 2026-12-21  
**Policy:** Zero weak defaults, zero plaintext passwords, zero direct SQL password-hash edits.

---

## 1. Account State Inspection (Live PostgreSQL)

Accounts created during Phase 13 live HTTP E2E validation (using ephemeral cryptographically random passwords that were never printed or stored):

| Username | Role | Active | Approved | Password Source |
| --- | --- | --- | --- | --- |
| `p13_admin` | `admin` | `true` | `true` | Ephemeral CSPRNG (not stored) |
| `p13_security_engineer` | `security_engineer` | `true` | `true` | Ephemeral CSPRNG (not stored) |
| `p13_soc_analyst` | `soc_analyst` | `true` | `true` | Ephemeral CSPRNG (not stored) |
| `p13_viewer` | `viewer` | **`false`** *(deactivated during E2E)* | `true` | Ephemeral CSPRNG (not stored) |

*Zero passwords or token hashes were recovered, printed, or silently replaced.*

## 2. Verified Account Security Controls

- **Password Hashing:** `bcrypt` with random per-user salt and cost factor **12** (`backend/app/security/passwords.py`).
- **Password Policy:** Minimum 10 characters, max 128, requires uppercase, lowercase, digit, special character, and blocks common weak passwords.
- **Session Tokens:** Cryptographically random 32-byte URL-safe tokens (`secrets.token_urlsafe(32)`); only the **SHA-256 digest** is stored in `user_sessions`.
- **Login Rate Limiting:** Sliding-window per-IP limit (`10` attempts / `60s` → HTTP `429` with `Retry-After`).
- **Account Lockout:** `5` consecutive failures → `15`-minute lockout (`locked_until` → HTTP `423`).
- **Approval Gate:** Only the first account (when `users` count = `0` and `ALLOW_FIRST_USER_BOOTSTRAP_ADMIN=true`) is auto-approved as `admin`; every subsequent user registers as unapproved `viewer` (`403` until admin approves).
- **Immediate Deactivation Revocation:** Setting `is_active=false` immediately sets `revoked_at` on all active sessions for that user.
- **Self-Lockout Guard:** Administrators cannot demote or deactivate their own active account (`400 Bad Request`).
- **Audit Log Hygiene:** Verified **0** `audit_logs` entries containing `password=`, `bearer `, or `secret_key`.

## 3. Supported Administrator Credential-Rotation Procedure (Zero Direct SQL Hash Edits)

Because `p13_admin` holds an unknown ephemeral password, when you want to take over the live DB with your own known password:

1. **Option A — Keep Existing Data & Add Your Own Admin Account (Recommended, requires your interactive approval):**
   - Temporarily enable a one-time operator recovery step inside the backend container (using `hash_password()` from `app.security.passwords` — never plaintext) with a password you supply interactively via `Read-Host -AsSecureString`, **or**
   - Register a new user via `POST /api/v1/auth/register` (pending approval) and approve + promote it via the existing admin session / approved recovery script, then deactivate `p13_admin` and revoke all its sessions.
2. **Option B — Clean Fresh Operational Users (only with explicit backup first):**
   - Run `.\scripts\backup_postgres.ps1` and verify SHA-256 manifest.
   - Only after explicit approval, clear only the 4 `p13_*` synthetic test accounts (preserving `security_events`, `alerts`, `correlated_incidents`, `incident_cases`, and `audit_logs`), then register your real bootstrap administrator through **Administration → Register**.
3. **Never** write real passwords into `.env.example`, Git, scripts, logs, or reports.
