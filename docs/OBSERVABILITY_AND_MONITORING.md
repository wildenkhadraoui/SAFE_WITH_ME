# SAFE_WITH_ME — Observability and Monitoring

## 1. Structured Logging & Correlation IDs

Implemented in [logging.py](file:///c:/Users/user/Documents/safewithme/backend/app/core/logging.py) and [middleware.py](file:///c:/Users/user/Documents/safewithme/backend/app/security/middleware.py):

- **Formats:** `LOG_FORMAT=text` (human-readable local dev) or `LOG_FORMAT=json` (single-line UTC JSON for log shippers).
- **Correlation IDs (`X-Request-ID`):** Every HTTP request receives a validated `X-Request-ID` (`^[A-Za-z0-9._-]{1,64}$`). Invalid or CRLF-injection-like headers are silently replaced with a fresh UUID4 hex string. The header is echoed in every response and included in unhandled 500 JSON responses.
- **Request Timing & Status:** `RequestLoggingMiddleware` logs `method`, `path`, `status_code`, and `duration_ms`. Routine `2xx` liveness probes (`/health`) log at `DEBUG` to avoid log noise; `4xx` log at `WARNING`; `5xx` log at `ERROR`.
- **Sensitive-Data Redaction:** `SensitiveDataFilter` scrubs `Bearer` tokens, `password`/`secret_key`/`api_key`/`access_token`/`wazuh_api_password`/`virustotal_api_key`/`abuseipdb_api_key`/`otx_api_key` values, and PostgreSQL URI passwords before logs reach stdout.
- **Safe Exceptions:** Unhandled exceptions log only `exc.__class__.__name__` + `request_id` and never return stack traces or internal DB details to clients.

## 2. Health Check Endpoints

| Endpoint | Purpose | Caching | Status Values |
| --- | --- | --- | --- |
| `GET /api/v1/health` | Fast process liveness check | None (~6.7 ms) | `ok` |
| `GET /api/v1/health/ready` | Database readiness (returns HTTP `503` when DB down; redacts raw driver text in `production`) | None | `ready`, `degraded` |
| `GET /api/v1/health/dependencies` | Truthful probe across all 8 runtime dependencies (`api`, `postgresql`, `ollama`, `ai_model`, `chromadb`, `embedding_model`, `dataset_storage`, `upload_storage`) | **15 s TTL** | `healthy`, `degraded`, `unavailable`, `not_configured` |
| `GET /api/v1/operations/integrations` | Authenticated live integration status (SIEM, parsers, AI, RAG, TI providers) | **15 s TTL** (Ollama) | Honest per-integration status |

## 3. Measured Health Latency (Phase 11)

- `GET /api/v1/health/dependencies` (cold, Docker offline — includes initial ONNX embedding + ChromaDB + DB TCP timeout + Ollama probe): `11,776.28 ms` (initial run) / `19,172.24 ms` (with `connect_timeout=3`, fresh process cold load).
- **Cache-TTL Defect Found & Fixed:** Recording `_DEPS_CACHE["ts"]` *before* probing caused a cold probe exceeding 15 s to expire immediately (`cached2=False`, `6,690.83 ms`). Fixed by recording `_DEPS_CACHE["ts"] = time.monotonic()` *after* probes finish.
- `GET /api/v1/health/dependencies` (cached hit within 15 s TTL, after fix): **`9.04 ms`** (`cached=True`, **~2,121× faster** than cold probe).
- `GET /api/v1/health` (liveness): **`6.67 ms`**.

## 4. Docker Log Rotation

All three services in `docker-compose.yml` enforce `json-file` log rotation (`max-size: "10m"`, `max-file: "3"`) to prevent unbounded disk growth.
