# SAFE_WITH_ME — Phase 15 Account Security Validation

**Date:** 2026-12-21  
**Policy:** Zero weak defaults, zero plaintext passwords, zero password-hash recovery, zero raw SQL hash edits.

---

## 1. Live PostgreSQL Account Inventory (No Password Hashes Exposed)

| Username | Role | Active | Approved | Failed Attempts | Locked | Active Sessions | Total Sessions |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `p13_admin` | `admin` | `true` | `true` | `0` | `false` | `1` | `1` |
| `p13_security_engineer` | `security_engineer` | `true` | `true` | `0` | `false` | `1` | `1` |
| `p13_soc_analyst` | `soc_analyst` | `true` | `true` | `0` | `false` | `1` | `1` |
| `p13_viewer` | `viewer` | **`false`** | `true` | `0` | `false` | `0` | `1` |

*Audit log secret scan (`audit_logs`):* **`0`** rows matching `password=`, `bearer `, or `secret_key`.

---

## 2. Password Rotation Workflow Implemented & Verified

Prior to Phase 15, SAFE_WITH_ME had registration, login, logout, and deactivation, **but no supported password-change or admin password-reset mechanism**. Phase 15 added:

1. **`POST /api/v1/auth/change-password`** ([auth.py](../../backend/app/api/auth.py))
   - Requires authenticated Bearer session (`401` verified live unauthenticated).
   - Verifies `current_password`, enforces `validate_password_strength(new_password)`, rejects reuse of current password.
   - Re-hashes with `bcrypt` (cost `12`), revokes **all other active sessions** for the user, and records `auth.password_change` in `audit_logs` with zero secrets.
2. **`POST /api/v1/admin/users/{user_id}/reset-password`** ([admin.py](../../backend/app/api/admin.py))
   - Requires `users:manage` permission (`401` verified live unauthenticated; `403` verified for non-admin in Pytest).
   - Enforces `validate_password_strength`, clears `failed_login_attempts` / `locked_until`, immediately revokes **all active sessions**, and logs `admin.password_reset` with zero secrets.
3. **[scripts/rotate_user_password.py](../../scripts/rotate_user_password.py)**
   - Interactive operator utility using `getpass.getpass()` (never accepts passwords via CLI args).
   - Enforces `validate_password_strength` and `hash_password()` (`bcrypt` cost `12`), revokes active sessions, logs `operator.password_rotate` to `audit_logs`.

### Verification
- `test_password_change_and_admin_reset_revoke_sessions_without_secret_leaks` in [test_security_phase8.py](../../backend/tests/test_security_phase8.py): **PASS** (`67 passed in 72.89s`).
- Live rebuilt container unauthenticated probes:
  - `POST /api/v1/auth/change-password` → **`401`**
  - `POST /api/v1/admin/users/fake/reset-password` → **`401`**

---

## 3. Credential Rotation Status for `p13_*` Accounts

**Status: `BLOCKED` (awaiting user-provided passwords / interactive approval).**

Existing credentials on `p13_admin`, `p13_security_engineer`, `p13_soc_analyst`, and `p13_viewer` were **not** silently modified. To rotate interactively inside the running backend container:

```powershell
# Copy the interactive script into the backend container and run interactively
docker cp scripts\rotate_user_password.py safe_with_me_backend:/tmp/rotate_user_password.py
docker exec -it safe_with_me_backend python /tmp/rotate_user_password.py --username p13_admin --actor operator
docker exec safe_with_me_backend rm -f /tmp/rotate_user_password.py
```

Repeat for any other `p13_*` account you wish to keep active (or deactivate unused test accounts from the Administration console after signing in as `p13_admin`).
