# SAFE_WITH_ME — Security Testing Report (Phase 8)

**Date:** 2026-12-20  
**Scope:** Authentication, password hashing, session lifecycle, RBAC, privilege escalation, rate limiting, account lockout, security headers, audit logging, upload/export safety, and expanded 21-case AI adversarial guardrail validation.

## 1. Automated Security Test Coverage (`backend/tests/test_security_phase8.py`)

| Test Case | Verified Control | Status |
|---|---|:---:|
| `test_password_policy_and_bcrypt_hashing` | Weak passwords rejected; bcrypt `$2*` hash + verify work properly. | **PASSED** |
| `test_unauthenticated_requests_rejected_and_security_headers_present` | All 9 core API paths fail closed with `HTTP 401`; `nosniff`, `DENY`, `no-referrer`, `no-store` headers present. | **PASSED** |
| `test_bootstrap_admin_approval_rbac_and_privilege_escalation_blocked` | Bootstrap admin works; subsequent user starts unapproved `viewer` (`403` login); approved `viewer` cannot mutate/escalate (`403`); promoted `soc_analyst` still blocked from admin/rules (`403`); deactivation immediately revokes session (`401`); DB stores only SHA-256 session digest; audit logs record events with zero password leakage. | **PASSED** |
| `test_session_expiration_logout_and_lockout_and_rate_limit` | Expired session returns `401`; 5 failed attempts trigger `423` lockout; 11 rapid attempts trigger `429` rate limit. | **PASSED** |
| `test_admin_cannot_self_demote_or_self_deactivate` | Anti-lockout guard returns `400` on self-demotion and self-deactivation. | **PASSED** |
| `test_expanded_21_case_adversarial_and_mitre_catalog_validation` | `17/17` server-side prompt-injection/social-engineering payloads caught; `4/4` fake MITRE IDs caught; `0/1` benign false positives. | **PASSED** |

**Executed command:** `backend\.venv\Scripts\pytest.exe tests -v` → **`46 passed in 51.05s`** (6 new Phase 8 tests + all 40 prior tests passing).

## 2. Prior Security Regression Tests Still Enforced

- `test_datasets.py`: bounded HTTP `413` upload cap, HTTP `422` executable rejection, path-traversal stripping, CWE-1236 CSV formula-injection neutralization (`'=CMD|...`).
- `test_rag.py`: upload validation, prompt-injection tag isolation (`</untrusted_knowledge>`).
- `test_ai.py`: prompt-injection tag neutralization, graceful fallback, optional `X-AI-API-Key` header guard.
- `test_health.py`: zero secret leakage in `/api/v1/system/status`, `enable_autonomous_response=False`, `response_simulation_mode=True`.

## 3. Known Security Limitations

1. Live PostgreSQL backup/restore and migration `0006`–`0007` apply are pending Docker Desktop startup.
2. In-memory login rate limiter is single-process only (use Redis or reverse-proxy limiting for multi-worker production).
3. Password hashing uses `bcrypt` (cost=12) rather than `Argon2id` (zero new native build deps); upgradeable later.
4. No TLS/HTTPS termination built into Uvicorn dev server — deploy behind HTTPS reverse proxy and keep bound to `127.0.0.1` for local use.
5. Deterministic injection regexes + MITRE allowlists are defense-in-depth, not mathematically complete prompt-injection prevention.
