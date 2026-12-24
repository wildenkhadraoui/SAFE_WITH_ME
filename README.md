# SAFE_WITH_ME — AI-Powered Security Operations and Threat Intelligence Platform

**SAFE_WITH_ME** is a local-first, full-stack, defensive Security Operations Center (SOC) platform combining SIEM/IDS telemetry ingestion, detection engineering, incident correlation, explainable risk scoring, MITRE ATT&CK mapping, threat intelligence enrichment, incident case management, and **evidence-grounded local AI investigation** powered by Ollama (`qwen2.5:1.5b`) and hybrid RAG (`ChromaDB` + CPU ONNX `all-MiniLM-L6-v2`).

> **Central Research Question:** Does fine-tuning a local Qwen model (LoRA/QLoRA) on cybersecurity investigation data improve performance compared with the original Qwen model enhanced with RAG?  
> **Current Research Status:** Optimized hybrid RAG + compact v2 prompting is implemented and benchmarked (`10%→0%` hallucination rate, `70%→85%` evidence grounding). Fine-tuning is honestly deferred because the isolated labeled training split (`train=2`) is not yet large enough for a credible LoRA/QLoRA claim.

---

## Project Status

**Release Candidate:** `v0.1.0` — **Phase 16 (`RELEASE READY WITH LIMITATIONS`)**  
All planned phases (0–16) are implemented and verified. See [FINAL_ACCEPTANCE_REPORT.md](docs/phase16/FINAL_ACCEPTANCE_REPORT.md) and [DEVELOPMENT_PROGRESS.md](DEVELOPMENT_PROGRESS.md).

- **Live Telemetry Policy:** Zero fabricated events, alerts, or metrics. Real and synthetic events are strictly tagged and isolated during correlation.
- **Safety Policy:** Autonomous response is **disabled** (`ENABLE_AUTONOMOUS_RESPONSE=false`); all incident response actions require human approval and execute strictly as `SIMULATED` records (`RESPONSE_SIMULATION_MODE=true`).

---

## Screenshots (Real Live Captures — Neon Cyber Shield UI)

> 📄 **Full Printable Report:** Download [SAFE_WITH_ME_Complete_Technical_Report.pdf](docs/SAFE_WITH_ME_Complete_Technical_Report.pdf) for the complete architecture, every single functionality (all 16 modules), AI/RAG pipeline, security controls, benchmarks, and live screenshot gallery.

### SOC Overview (`8/8` Healthy Dependencies, Live Severity Cards & Charts)
![SAFE_WITH_ME SOC Overview](docs/screenshots/overview_dashboard.png)

### Events Explorer & Alerts Triage
![SAFE_WITH_ME Events Explorer](docs/screenshots/events_explorer.png)
![SAFE_WITH_ME Alerts Triage](docs/screenshots/alerts_triage.png)

### AI Security Analyst (Local `qwen2.5:1.5b`) & Hybrid RAG Knowledge Base (`49` Vectors)
![SAFE_WITH_ME AI Security Analyst](docs/screenshots/ai_analyst_rag.png)
![SAFE_WITH_ME Knowledge Base](docs/screenshots/knowledge_base.png)

### Incident Management, Risk Analysis & Integrations
![SAFE_WITH_ME Incident Management](docs/screenshots/incidents_management.png)
![SAFE_WITH_ME Risk Analysis](docs/screenshots/risk_analysis.png)
![SAFE_WITH_ME Integrations](docs/screenshots/integrations_live.png)

### AI Model Laboratory & Security Sign-In (RBAC Enforced, Zero Secrets)
![SAFE_WITH_ME AI Model Laboratory](docs/screenshots/ai_model_laboratory.png)
![SAFE_WITH_ME Settings & Guardrails](docs/screenshots/settings_guardrails.png)
![SAFE_WITH_ME Administration Login](docs/screenshots/admin_login.png)

---

## Key Features

- **Telemetry & Normalization:** Suricata EVE JSON/NDJSON, Windows Sysmon & Security EVTX JSON, Linux `auth.log`/syslog, Wazuh alerts (optional API client), SHA-256 deduplication, synthetic vs real origin tagging.
- **Detection & Risk:** 7 configurable rules, deduplicated alerts, Union-Find correlation, explainable 0–100 EGAP risk scoring, verified local MITRE ATT&CK catalog, local IOC store + optional server-side VirusTotal/AbuseIPDB/OTX hooks.
- **Local AI Analyst:** Ollama `qwen2.5:1.5b` (no cloud API key required), compact v2 `SOC_SYSTEM_PROMPT`, evidence vs interpretation vs uncertainty separation, 34-pattern prompt-injection detector, server-side citation & MITRE auditing, graceful fallback.
- **Hybrid RAG & Knowledge Intelligence:** Embedded ChromaDB `1.5.9` + cached CPU ONNX `all-MiniLM-L6-v2` (384-dim, zero GPU VRAM contention), multi-format upload (PDF/TXT/MD/DOCX/JSON/CSV), hybrid fusion (`alpha=0.50`) + deterministic reranker, deleted-doc stale-vector filtering.
- **Dataset Engineering & Evaluation:** Curated 10-entry Hugging Face catalog, provenance tracking, stratified splits (`seed=42`), `APPLICABLE`/`NOT_APPLICABLE` rule evaluation, append-only AI Model Laboratory, 30-case Security v3 suite, CWE-1236 safe CSV/JSON exports.
- **SOC Operations & Security:** Full incident lifecycle, chronological timeline, analyst notes & evidence, bulk alert triage, Integrations & Settings views, strictly `SIMULATED` response approval workflow, `bcrypt` (cost=12) auth, SHA-256 opaque sessions, 4-role/22-permission RBAC, rate limiting/lockout, password change/reset + interactive CLI, immutable audit logs, SHA-256 backup/restore drills.

---

## Architecture & Technology Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | React 18, TypeScript, Vite 6, Tailwind CSS, Lucide Icons, Recharts, Nginx 1.27 Alpine |
| **Backend** | Python 3.11, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, `bcrypt`, `httpx` |
| **Database** | PostgreSQL 16 Alpine (22 tables, Alembic `0008_phase10_incidents_response`) |
| **AI & RAG** | Ollama (`qwen2.5:1.5b`), embedded ChromaDB `1.5.9`, ONNX Runtime CPU (`all-MiniLM-L6-v2`) |
| **QA & DevSecOps** | Pytest `9.2`, Ruff, Vitest `4.1`, Playwright `1.66` (Edge), `pip-audit`, Docker Compose, GitHub Actions CI |

Full architecture documentation with **10 Mermaid diagrams**: [docs/architecture/SYSTEM_ARCHITECTURE.md](docs/architecture/SYSTEM_ARCHITECTURE.md).

---

## Measured Evaluation Results (Historical Verified Benchmarks)

| Evaluation | Metric | Result | Source |
| --- | --- | --- | --- |
| Phase 7 4-Way RAG Ablation (`qwen2.5:1.5b`) | Hallucination rate | **`10% → 0%`** | [MODEL_EVALUATION.md](docs/research/MODEL_EVALUATION.md) |
| Phase 7 4-Way RAG Ablation (`qwen2.5:1.5b`) | Evidence grounding | **`70% → 85%`** | [MODEL_EVALUATION.md](docs/research/MODEL_EVALUATION.md) |
| Phase 12 Hybrid RAG Benchmark | Citations included | **`0% → 80%`** | [MODEL_EVALUATION.md](docs/research/MODEL_EVALUATION.md) |
| Phase 12 / 12.1 Retrieval Sweep (`k=5`, rerank) | `HitRate@5` / `MRR` / Latency | **`1.00` / `0.90` / `28.1 ms`** | [RAG_EVALUATION.md](docs/research/RAG_EVALUATION.md) |
| Phase 12 / 12.1 Security v3 (30 cases) | `TP / FP / TN / FN` | **`26 / 0 / 4 / 0` (`100%` recall)** | [SECURITY_EVALUATION.md](docs/research/SECURITY_EVALUATION.md) |

---

## Quick Start (Windows PowerShell)

```powershell
# 1. Configure environment (never commit .env)
Copy-Item .env.example .env

# 2. Check prerequisites & secret hygiene
powershell.exe -ExecutionPolicy Bypass -File scripts\preflight_check.ps1

# 3. Build & start 3-container Docker Compose stack (preserves all volumes)
powershell.exe -ExecutionPolicy Bypass -File scripts\start_stack.ps1 -Build

# 4. Verify 8/8 dependency health & Nginx headers
powershell.exe -ExecutionPolicy Bypass -File scripts\verify_stack_health.ps1

# 5. Stop cleanly WITHOUT deleting persistent volumes
powershell.exe -ExecutionPolicy Bypass -File scripts\stop_stack.ps1
```

- **Frontend UI:** `http://127.0.0.1:3000`
- **Backend API:** `http://127.0.0.1:8000`
- **OpenAPI Docs** *(disabled when `APP_ENV=production`)*: `http://127.0.0.1:8000/docs`

See [Installation Guide](docs/deployment/INSTALLATION_GUIDE.md), [Configuration Guide](docs/deployment/CONFIGURATION_GUIDE.md), and [Troubleshooting](docs/deployment/TROUBLESHOOTING.md).

---

## Testing & Quality Gates

```powershell
# Backend (Pytest + Ruff + pip check)
backend\.venv\Scripts\python.exe -m pytest backend\tests -v
backend\.venv\Scripts\ruff.exe check backend\app backend\tests scripts
backend\.venv\Scripts\python.exe -m pip check

# Frontend (Vitest + TypeScript + Production Build)
npm.cmd --prefix frontend test -- --run
npx.cmd --prefix frontend tsc -p frontend/tsconfig.json --noEmit
npm.cmd --prefix frontend run build

# Docker Compose & Dependency Audits
docker compose config -q
npm.cmd --prefix frontend audit --omit=dev
backend\.venv\Scripts\python.exe -m pip_audit

# Browser E2E (Playwright, uses local Microsoft Edge)
cd frontend
npx.cmd playwright test
```

---

## Documentation Index

- **Complete Technical PDF:** [SAFE_WITH_ME_Complete_Technical_Report.pdf](docs/SAFE_WITH_ME_Complete_Technical_Report.pdf)
- **Architecture (10 Diagrams):** [System](docs/architecture/SYSTEM_ARCHITECTURE.md) · [Backend](docs/architecture/BACKEND_ARCHITECTURE.md) · [Frontend](docs/architecture/FRONTEND_ARCHITECTURE.md) · [Database](docs/architecture/DATABASE_ARCHITECTURE.md) · [AI](docs/architecture/AI_ARCHITECTURE.md) · [RAG](docs/architecture/RAG_ARCHITECTURE.md) · [Security](docs/architecture/SECURITY_ARCHITECTURE.md)
- **Deployment:** [Installation](docs/deployment/INSTALLATION_GUIDE.md) · [Docker](docs/deployment/DOCKER_DEPLOYMENT.md) · [Configuration](docs/deployment/CONFIGURATION_GUIDE.md) · [Backup & Restore](docs/deployment/BACKUP_AND_RESTORE.md) · [Troubleshooting](docs/deployment/TROUBLESHOOTING.md)
- **User Guides:** [User](docs/user-guides/USER_GUIDE.md) · [SOC Analyst](docs/user-guides/SOC_ANALYST_GUIDE.md) · [Incident Response](docs/user-guides/INCIDENT_RESPONSE_GUIDE.md) · [AI Analyst](docs/user-guides/AI_ANALYST_GUIDE.md) · [Administration](docs/user-guides/ADMINISTRATION_GUIDE.md)
- **Research:** [Datasets](docs/research/DATASET_METHODOLOGY.md) · [Model Eval](docs/research/MODEL_EVALUATION.md) · [RAG Eval](docs/research/RAG_EVALUATION.md) · [Security Eval](docs/research/SECURITY_EVALUATION.md) · [Limitations & Future Work](docs/research/LIMITATIONS_AND_FUTURE_WORK.md)
- **Phase 16 Final Release & Portfolio:** [Implementation Report](docs/phase16/PHASE16_IMPLEMENTATION_REPORT.md) · [Final Acceptance](docs/phase16/FINAL_ACCEPTANCE_REPORT.md) · [Technical Review](docs/phase16/FINAL_TECHNICAL_REVIEW.md) · [Security Review](docs/phase16/FINAL_SECURITY_REVIEW.md) · [Release Report](docs/phase16/FINAL_RELEASE_REPORT.md) · [Portfolio Package](docs/phase16/PORTFOLIO_PACKAGE.md)

---

## Known Limitations

- Authenticated Playwright tests (3 skipped) and 7 authenticated screenshots await interactive credential rotation for `p13_admin` via [scripts/rotate_user_password.py](scripts/rotate_user_password.py).
- `pip-audit` reports 8 unique unresolved advisories in already-latest `chromadb 1.5.9` (remote-server-only vectors; embedded local mode used) and transitive `orjson 3.13.0` with no upstream patch yet ([PYTHON_DEPENDENCY_AUDIT.md](docs/phase15/PYTHON_DEPENDENCY_AUDIT.md)).
- Remote GitHub Actions CI execution (`.github/workflows/ci.yml`) is `NOT TESTED` (no commits/pushes made).
- Fine-tuning (LoRA/QLoRA) and optional `qwen2.5:3b` benchmarking remain deferred.
- Localhost-first `sessionStorage` Bearer tokens must be upgraded to TLS + CSP + `HttpOnly; Secure; SameSite=Strict` cookies + CSRF before LAN/WAN hosting.

---

## Contributing, Security & License

- [CONTRIBUTING.md](CONTRIBUTING.md) · [SECURITY.md](SECURITY.md) · [CHANGELOG.md](CHANGELOG.md)
- Licensed under the [MIT License](LICENSE) *(Copyright © 2026 SAFE_WITH_ME Project Contributors)*.
