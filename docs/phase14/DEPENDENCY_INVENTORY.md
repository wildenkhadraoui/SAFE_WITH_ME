# SAFE_WITH_ME — Software Dependency Inventory (Phase 14)

**Date:** 2026-12-21  
**Python Environment:** `backend\.venv` (`Python 3.11.9`) — `pip check`: **`No broken requirements found.`**  
**Node/Frontend Audit:** `npm audit` (full + prod) — **`found 0 vulnerabilities`**

---

## 1. Core Backend Dependencies (Direct & Key Transitive)

| Package | Installed Version | Purpose |
| --- | --- | --- |
| `fastapi` | `0.168.3` | REST API framework |
| `uvicorn` | `0.58.0` | ASGI server |
| `pydantic` / `pydantic-settings` | `2.14.4` / `2.16.4` | Schema validation & typed env config |
| `SQLAlchemy` | `2.1.10` | ORM & parameterized SQL safety |
| `alembic` | `1.20.1` | Database migrations (`0001`→`0008`) |
| `psycopg` / `psycopg-binary` | `3.3.10` | PostgreSQL 16 driver |
| `bcrypt` | `5.1.0` | Password hashing (cost=12) |
| `httpx` | `0.29.0` | Async/sync HTTP client (Ollama/Wazuh/tests) |
| `chromadb` | `1.5.9` | Persistent local vector store |
| `onnxruntime` | `1.32.0` | CPU ONNX runtime (`all-MiniLM-L6-v2`) |
| `tokenizers` | `1.0.0` | Fast tokenizer (handled via `compile()` API) |
| `pypdf` | `6.21.4` | PDF text extraction |
| `python-docx` | `1.2.0` | DOCX text extraction |
| `python-multipart` | `0.0.37` | Bounded file uploads |
| `python-dotenv` | `1.2.4` | `.env` loading |
| `pytest` / `ruff` | `8.4.2` / `0.17.8` | Dev testing & linting |

## 2. Frontend Dependencies (`frontend/package.json`)

| Package | Range | Scope |
| --- | --- | --- |
| `react` / `react-dom` | `^18.3.1` | Runtime UI |
| `lucide-react` | `^0.468.0` | Icons |
| `recharts` | `^2.15.0` | Evaluation & SOC charts |
| `vite` | `^6.0.3` (locked `6.4.6`) | Build & dev server |
| `typescript` | `^5.7.2` | Strict static typing |
| `tailwindcss` | `^3.4.16` | Styling |
| `vitest` | `^4.1.12` | Unit/UI tests (`0` vulns) |
| `@testing-library/react` / `jest-dom` | `^16.1.0` / `^6.6.3` | Component assertions |

## 3. Container Base Images

- `postgres:16-alpine`
- `python:3.11-slim`
- `node:22-alpine` (multi-stage build only)
- `nginx:1.27-alpine` (final frontend runtime)

## 4. Audit Notes & Limitations

- **`pip-audit`:** Not installed locally; Python packages were checked for dependency consistency via `pip check` (`No broken requirements found.`). Run `pip-audit` in CI or online environment when network allows.
- **No unapproved major upgrades** were applied.
- **Lockfiles:** `frontend/package-lock.json` enables reproducible `npm ci` inside Docker and CI.
