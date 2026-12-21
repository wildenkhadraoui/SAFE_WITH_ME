# Security Policy

## Supported Version

| Version | Status | Deployment Scope |
| --- | --- | --- |
| `0.1.0` | Active release candidate | Localhost-first defensive lab / single-node Docker Compose |

## Defensive Scope & Hard Safety Guardrails

- **No Autonomous Response:** `ENABLE_AUTONOMOUS_RESPONSE` defaults to `false` and is enforced at startup in `APP_ENV=production`.
- **Simulation Only:** All incident response actions (`block_ip`, `contain_host`, `isolate_account`, `preserve_evidence`, `escalate`) require human approval and execute strictly as `SIMULATED` database records.
- **Localhost-First Binding:** Docker Compose binds PostgreSQL (`5432`), FastAPI (`8000`), and Nginx (`3000`) to `127.0.0.1` only.
- **AI Untrusted-Data Isolation:** Logs, alerts, and retrieved RAG chunks are wrapped in untrusted delimiters, screened by a 34-pattern prompt-injection detector, and validated server-side against the verified local MITRE ATT&CK catalog and retrieved citation list.

## Security Requirements Before Any Remote / Multi-User Hosting

Do **not** expose SAFE_WITH_ME directly to the public internet without:

1. TLS 1.2+/1.3 termination via a reverse proxy.
2. `APP_ENV=production`, `APP_DEBUG=false`, `ENABLE_API_DOCS=false`, random `SECRET_KEY` (≥32 chars), strong database password, and explicit HTTPS `CORS_ORIGINS`.
3. Enforced `Content-Security-Policy` header in Nginx.
4. Migrating frontend auth tokens from `sessionStorage` Bearer tokens to `HttpOnly; Secure; SameSite=Strict` cookies with CSRF token verification on mutating endpoints.
5. External rate limiting (Redis or reverse proxy) if scaling beyond a single node.

## Known Upstream Dependency Advisories

As of 2026-12-21, `pip-audit` reports **8 unique advisories** affecting already-latest PyPI versions with no upstream patch yet (`chromadb 1.5.9` remote-server advisories — SAFE_WITH_ME uses embedded local `PersistentClient` only — and transitive `orjson 3.13.0`). See [docs/phase15/PYTHON_DEPENDENCY_AUDIT.md](docs/phase15/PYTHON_DEPENDENCY_AUDIT.md).

## Reporting a Vulnerability

Do **not** open a public issue containing credentials, exploit payloads targeting real infrastructure, or private logs. Report suspected vulnerabilities privately to the repository maintainer with:

- Affected component / endpoint / file path
- Minimal reproduction steps in an isolated lab environment
- Potential defensive impact and suggested remediation

Because this is an educational open-source portfolio project without a commercial SLA, reports are triaged on a best-effort basis.
