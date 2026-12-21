# Contributing to SAFE_WITH_ME

Thank you for your interest in **SAFE_WITH_ME** — an educational, defensive AI-powered Security Operations Center (SOC) platform.

## Core Principles

1. **Defensive Use Only:** All parsers, detection rules, datasets, and response simulations must remain strictly defensive and safe for authorized lab environments.
2. **Human-in-the-Loop Safety:** Never add autonomous destructive response execution or OS-level command execution triggered by an LLM. Keep `ENABLE_AUTONOMOUS_RESPONSE=false` and `RESPONSE_SIMULATION_MODE=true`.
3. **Zero Fabricated Data:** Never commit fake live telemetry, fake evaluation metrics, or invented screenshots. Tag synthetic test data explicitly as `synthetic`.
4. **Local-First & Zero Paid API Keys:** Core monitoring, detection, RAG, and AI investigation must remain functional without paid external APIs.
5. **Secret Hygiene:** Never commit `.env` files, API keys, credentials, private logs, backups (`backups/`), or local vector stores (`backend/chroma_db/`).

## Development Setup

```powershell
# Backend
python -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt -r backend\requirements-dev.txt

# Frontend
cd frontend
npm.cmd install
```

## Quality Gates Before Opening a Pull Request

Run all automated checks from the repository root:

```powershell
.\scripts\run_regression.ps1
```

Or individually:

- **Backend tests:** `backend\.venv\Scripts\python.exe -m pytest backend\tests -v`
- **Backend lint:** `backend\.venv\Scripts\ruff.exe check backend\app backend\tests scripts`
- **Python dependency checks:** `backend\.venv\Scripts\python.exe -m pip check`
- **Frontend tests:** `npm.cmd --prefix frontend test -- --run`
- **TypeScript:** `npx.cmd --prefix frontend tsc -p frontend/tsconfig.json --noEmit`
- **Production build:** `npm.cmd --prefix frontend run build`
- **Docker Compose config:** `docker compose config -q`

## Code & Documentation Guidelines

- Match existing module boundaries under `backend/app/` and `frontend/src/`.
- Preserve historical phase reports and append-only AI experiment JSON artifacts.
- Add targeted unit/integration tests for every bug fix or behavior change.
- Update relevant guides under `docs/` when changing configuration, APIs, or security posture.
