# SAFE_WITH_ME — API Security Architecture (Phase 8)

## 1. Defense-in-Depth Controls

| Control | Implementation | Location |
|---|---|---|
| **Authentication (fail-closed)** | Opaque Bearer token verified against `user_sessions.token_hash` (SHA-256), expiration, `is_active`, and `is_approved`. | `backend/app/security/deps.py` |
| **RBAC Authorization** | Router- and endpoint-level `Depends(require_permission(...))` on every protected router (`agents`, `integrations`, `events`, `detection`, `intelligence`, `ai`, `ai_eval`, `rag`, `datasets`, `admin`). | `backend/app/api/*.py` |
| **Public Endpoints (Intentional)** | Only `/`, `/api/v1/health`, `/api/v1/health/ready`, `/api/v1/system/status` (aggregate counts, zero secrets), `/api/v1/auth/register`, and `/api/v1/auth/login`. | `health.py`, `system.py`, `auth.py` |
| **Security Headers** | `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `X-Permitted-Cross-Domain-Policies: none`, `Cache-Control: no-store` on `/api/*`. | `backend/app/security/middleware.py` |
| **Safe Error Handling** | Global exception handler catches unexpected errors and returns generic `500` JSON without stack traces, credentials, or SQL strings. | `backend/app/security/middleware.py` |
| **CORS Restrictions** | Explicit origin allowlist (`CORS_ORIGINS`), restricted headers (`Authorization`, `Content-Type`, `Accept`, `X-AI-API-Key`). | `backend/app/main.py` |
| **Upload & Export Safety** | Bounded stream reads (`max_bytes + 1` → `413`), extension allowlists (`422`), path-traversal filename sanitization, SHA-256 deduplication, CWE-1236 CSV formula neutralization (`sanitize_csv_cell`). | `rag/document_parser.py`, `datasets/importer.py`, `datasets/taxonomy.py` |
| **Rate Limiting & Lockout** | Per-IP login sliding window (`429`) + per-account failed-attempt lockout (`423`). | `backend/app/security/rate_limit.py`, `api/auth.py` |
| **Audit Logging** | Records auth events, failures, denials (`authz.denied`), role changes, rule updates, alert status changes, IOC changes, dataset imports/splits/evals, RAG ingests/deletes, and AI requests. Zero passwords/tokens logged. | `audit_logs` table |

## 2. Deployment Exposure Warning

Do **not** expose SAFE_WITH_ME directly to the public internet without:
1. TLS termination (HTTPS) at a reverse proxy (Nginx / Caddy / Traefik) with HSTS.
2. Changing `SECRET_KEY`, database passwords, and disabling `ALLOW_FIRST_USER_BOOTSTRAP_ADMIN` after creating the initial admin.
3. Moving rate limiting to Redis/reverse-proxy if running multiple worker processes (current limiter is in-memory per process).
4. Enabling PostgreSQL network isolation (bind `5432` to internal Docker network / `127.0.0.1` only).
