# SAFE_WITH_ME — Security Architecture

## 1. Authentication & RBAC Flow (Diagram 8)

```mermaid
flowchart TB
    REQ["Incoming Request (/api/v1/*)"] --> RL["Per-IP Sliding-Window Rate Limiter (10 / 60s -> 429)"]
    RL --> LOGIN["POST /auth/login"]
    LOGIN --> LOCK{"locked_until > now?"}
    LOCK -->|Yes| R423["423 Locked + AuditLog"]
    LOCK -->|No| PW["bcrypt(cost=12) Verify"]
    PW -->|Fail| INC["Increment Failures (5 -> 15m Lock) -> 401"]
    PW -->|OK| APPROV{"is_active & is_approved?"}
    APPROV -->|No| R403["403 Forbidden + AuditLog"]
    APPROV -->|Yes| TOK["Generate 32-byte Token -> Store SHA-256 Digest in user_sessions"]

    TOK --> API["Protected Route Call (Authorization: Bearer ...)"]
    API --> VER{"Valid, Unexpired, Unrevoked?"}
    VER -->|No| R401["401 Unauthorized"]
    VER -->|Yes| RBAC{"has_permission(role, perm)?"}
    RBAC -->|No| DENY["403 Forbidden + audit_logs (authz.denied)"]
    RBAC -->|Yes| EXEC["Execute Handler + Write AuditLog"]
```

## 2. Role & Permission Model (4 Roles / 22 Permissions)

| Role | Access Summary |
| --- | --- |
| `admin` | Full access including `users:manage`, `audit:read`, password resets, session revocation |
| `security_engineer` | Ingestion, detection rules, datasets, knowledge base, threat intel, response simulation approvals |
| `soc_analyst` | Alert triage, correlation, incident investigation/notes, AI analysis, read-only rules/settings |
| `viewer` | Read-only dashboards, events, alerts, incidents, MITRE, evaluation summaries |

## 3. Defense-in-Depth Controls

- **Password Rotation & Revocation:** `POST /auth/change-password` revokes *other* active sessions; `POST /admin/users/{id}/reset-password`, user deactivation, and `scripts/rotate_user_password.py` revoke *all* active sessions.
- **Headers & Redaction:** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store` on `/api/*`, `server_tokens off` in Nginx, `SensitiveDataFilter` scrubbing secrets from logs.
- **Response Safety:** `ENABLE_AUTONOMOUS_RESPONSE=false`, `RESPONSE_SIMULATION_MODE=true`; zero OS command execution or network changes.
- **Export Hygiene:** CWE-1236 formula-injection neutralization (`sanitize_csv_cell`) on CSV exports.
- **Production Gate:** `Settings.validate_production_readiness()` aborts startup if `APP_ENV=production` has `APP_DEBUG=true`, insecure `SECRET_KEY`, placeholder DB password, wildcard CORS, or autonomous response enabled.
