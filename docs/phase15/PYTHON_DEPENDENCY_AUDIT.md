# SAFE_WITH_ME — Phase 15 Python Dependency Security Audit

**Date:** 2026-12-21  
**Tool Used:** `pip-audit` (installed in development virtual environment `backend\.venv` only; **not** added to production `backend/requirements.txt`)  
**Scope:** Installed `backend\.venv` environment + `backend/requirements.txt` & `backend/requirements-dev.txt`

---

## 1. Audit Summary (Before → After)

| Scan | Status | Raw Advisory Rows | Unique `(package, ID)` | Affected Packages |
| --- | --- | --- | --- | --- |
| **Baseline (`pip_audit_env.json`)** | Vulnerabilities found (`exit=1`) | 20 | 14 | `chromadb`, `orjson`, `pytest`, `setuptools` |
| **Post-Remediation (`pip_audit_after.json`)** | Vulnerabilities found — **no upstream fix available yet** (`exit=1`) | 9 | 8 | `chromadb`, `orjson` |

*Dependency consistency (`pip check`):* **`No broken requirements found.`**

---

## 2. Remediated Findings (Fixed & Verified)

| Package | Old Version | Remediated Spec / Action | Vulnerability IDs Fixed | Fix Version Required |
| --- | --- | --- | --- | --- |
| `setuptools` | `65.5.0` | Upgraded in `backend\.venv` (`>=84.1.0`, dev/packaging tool only; not in `requirements.txt`) | `PYSEC-2022-43012` (`CVE-2022-40897`), `PYSEC-2026-1918` (`CVE-2024-6345`), `PYSEC-2025-49` (`CVE-2025-47273`), `PYSEC-2026-3447` (`CVE-2026-59890`), `GHSA-xmj3-9gf7-h52w` | `65.5.1` / `70.0.0` / `78.1.1` / `83.0.0` / `84.1.0` |
| `pytest` | `8.4.2` | Updated `backend/requirements-dev.txt` to `pytest>=9.0.3,<10.0.0` and upgraded in `backend\.venv` | `PYSEC-2026-1845` (`CVE-2025-71176` — UNIX `/tmp/pytest-of-{user}` predictable temp dir) | `9.0.3` |

---

## 3. Unresolved Findings (No Upstream Fix Available Yet)

Both packages are already at the **latest version published on PyPI** as of 2026-12-21 (`pip index versions`). Neither has an upstream patched release listed by OSV/`pip-audit`.

| Package | Installed / Latest | ID | Aliases | Fix Version | Exposure & Compensating Controls in SAFE_WITH_ME |
| --- | --- | --- | --- | --- | --- |
| `chromadb` | `1.5.9` | `PYSEC-2026-311` | `CVE-2026-45829`, `GHSA-f4j7-r4q5-qw2c` | *(none)* | Remote server API code injection via `trust_remote_code`. **Not exposed:** SAFE_WITH_ME uses embedded local `PersistentClient` only, no Chroma HTTP server, and custom `LocalMiniLMProvider` ONNX embeddings (no user-supplied model repos). |
| `chromadb` | `1.5.9` | `PYSEC-2026-3814` | `CVE-2026-45833`, `GHSA-36p7-vc44-83pf` | *(none)* | Authenticated remote server API `trust_remote_code` injection. **Not exposed:** embedded local mode only; Chroma server disabled. |
| `chromadb` | `1.5.9` | `PYSEC-2026-3815` | `CVE-2026-45831`, `GHSA-xph7-9rjv-w5fr` | *(none)* | `SimpleRBACAuthorizationProvider` tenant/db/collection bypass. **Not exposed:** FastAPI enforces RBAC before any RAG call; Chroma RBAC provider is not used. |
| `chromadb` | `1.5.9` | `PYSEC-2026-3813` | `CVE-2026-45830`, `GHSA-2wm9-hf6c-p5cr` | *(none)* | Cross-tenant authorization bypass on Chroma HTTP server. **Not exposed:** single-tenant local `PersistentClient`, localhost-only binding. |
| `orjson` | `3.13.0` | `PYSEC-2026-4404` | `CVE-2026-111186`, `GHSA-gxwc-9pfr-x84p` | *(none)* | `orjson.dumps()` buffer sizing bug on lists/tuples containing strings followed by numbers. Transitive dep of `chromadb`; SAFE_WITH_ME does not call `orjson.dumps()` directly on untrusted API inputs. |
| `orjson` | `3.13.0` | `PYSEC-2026-4405` | `CVE-2026-111189`, `GHSA-xx49-6mph-j9xm` | *(none)* | `orjson.loads()` on released `memoryview`. Not called by SAFE_WITH_ME application code. |
| `orjson` | `3.13.0` | `PYSEC-2026-4403` | `CVE-2026-111182`, `GHSA-8w9h-qcf8-jg86` | *(none)* | `orjson.loads()` 64-bit object-key hash collision reuse. Not called by SAFE_WITH_ME application code; API JSON parsing uses FastAPI/Pydantic stdlib/Rust stack. |
| `orjson` | `3.13.0` | `PYSEC-2026-4406` | `CVE-2026-120506`, `GHSA-x24x-6cph-g679` | *(none)* | `orjson.dumps()` nested array closing-bracket buffer sizing. Transitive dep of `chromadb`; monitor upstream release. |

*Note on severity:* OSV output returned by `pip-audit` does not assign CVSS scores for every advisory; therefore no CVSS severity numbers are invented here.

---

## 4. Recommended Monitoring & Remediation Policy

1. Re-run `backend\.venv\Scripts\python.exe -m pip_audit` periodically (or add a non-blocking scheduled CI check) to detect patched releases of `chromadb` and `orjson`.
2. Never run ChromaDB in remote HTTP server mode without upstream fixes for `CVE-2026-45829/30/31/33`.
3. Never assume a clean or mitigated dependency scan guarantees complete security against unknown or zero-day vulnerabilities.
4. Keep `frontend` checked alongside backend: post-Playwright install `npm audit --omit=dev` reports **`found 0 vulnerabilities`**.
