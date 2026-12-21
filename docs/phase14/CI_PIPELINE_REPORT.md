# SAFE_WITH_ME — CI Pipeline Report (Phase 14)

**Workflow File:** [.github/workflows/ci.yml](../../.github/workflows/ci.yml)  
**Status:** **Implemented (Static file ready; remote GitHub execution NOT TESTED — no commits/pushes performed per project rules)**

---

## 1. Pipeline Jobs

| Job | Runs On | External Services Required | Checks Executed |
| --- | --- | --- | --- |
| `backend-quality` | `ubuntu-latest` | None (offline/mocked) | `pip check`, `ruff check app tests`, `alembic upgrade head --sql` (verifies `0008_phase10_incidents_response`), `pytest tests -v` |
| `frontend-quality` | `ubuntu-latest` | None | `npm ci`, `npm audit --omit=dev`, `npx tsc --noEmit`, `npm test -- --run`, `npm run build` |
| `infra-and-security-static` | `ubuntu-latest` | None | `docker compose config -q`, forbids tracked `.env`/`.pem`/`.key`/`backups/`, cloud API key pattern scan, asserts `enable_autonomous_response: bool = False` |
| `integration-docker-optional` | `ubuntu-latest` (`workflow_dispatch` only) | Docker + optional self-hosted Ollama runner | `docker compose build` (notes live Ollama `qwen2.5:1.5b` requirement) |

## 2. Security & Hygiene Choices

- Least-privilege `permissions: contents: read`.
- Zero hardcoded secrets or tokens in workflow YAML.
- Dependency caching enabled for both `pip` and `npm`.
- Every offline gate in the CI workflow mirrors the exact commands executed locally in `scripts/run_regression.ps1`.
