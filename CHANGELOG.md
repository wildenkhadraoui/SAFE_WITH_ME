# Changelog

All notable milestones of **SAFE_WITH_ME** are documented here. Historical phase reports remain preserved verbatim under `docs/`.

## [0.1.0] — 2026-12-21 (Phase 16 Final Release Candidate)

### Added
- **Phases 0–1:** Hardware/environment inspection, FastAPI + SQLAlchemy 2.0 + Alembic + PostgreSQL foundation, React/Vite/Tailwind dark SOC UI, Docker Compose setup, and project rebrand to `SAFE_WITH_ME`.
- **Phase 2:** Normalized telemetry schema, Suricata EVE JSON, Windows Sysmon/Security, Linux `auth.log`/syslog parsers, Wazuh client, SHA-256 deduplication, synthetic origin tagging, and Events Explorer UI.
- **Phase 3:** 7 configurable detection rules, deduplicated alerts, Union-Find correlation, explainable 0–100 EGAP risk scoring, verified local MITRE ATT&CK catalog, local IOC store, and optional server-side VirusTotal/AbuseIPDB/OTX hooks.
- **Phase 4:** Local AI integration with Ollama (`qwen2.5:1.5b`), structured outputs, prompt-injection guards, evidence/interpretation separation, and persisted conversation history (`0004_phase4_ai_conversations`).
- **Phase 5:** Persistent `chromadb` vector store + cached CPU ONNX `all-MiniLM-L6-v2` (384-dim) embeddings, multi-format document ingestion, hybrid search, and source citations (`0005_phase5_rag`).
- **Phase 6:** Provenance-tracked Hugging Face cybersecurity dataset catalog, stratified sampling (`seed=42`), leakage-free splitting, and `APPLICABLE`/`NOT_APPLICABLE` rule evaluation (`0006_phase6_datasets`).
- **Phase 7:** Versioned AI evaluation dataset (`ai_eval_v1.jsonl`), deterministic metrics, compact `prompt_v2`, 4-way RAG ablation, AI Model Laboratory UI, and honest fine-tuning feasibility deferral.
- **Phase 8:** `bcrypt` (cost=12) auth, password policy, first-user bootstrap admin + approval gate, opaque SHA-256 server-side sessions (`0007_phase8_auth_rbac`), rate limiting (`429`), lockout (`423`), 4-role / 22-permission RBAC, security headers, 23-pattern injection detector, Administration UI, and PS1 backup/restore scripts.
- **Phase 9:** Global `AuthContext`, centralized `apiFetch()`, `React.lazy` code splitting, hardened localhost-only `docker-compose.yml`, and Workflows A–E test suite.
- **Phase 10:** Incident case lifecycle, chronological timeline, collaboration notes/evidence, bulk alert triage, Integrations & Settings pages, CWE-1236 safe exports, and strictly `SIMULATED` response approval workflow (`0008_phase10_incidents_response`).
- **Phase 11:** Production config validator, structured JSON/text logging + `X-Request-ID` + `SensitiveDataFilter`, cached `/api/v1/health/dependencies`, UTF-8-safe backup/restore + SHA-256 manifest verification, live PG upgrade (`0005→0008`, 22 tables), and isolated restore drill.
- **Phase 12 & 12.1:** Append-only experiment history/exports, deterministic RAG reranker + IR metrics, server-side citation & MITRE auditing, 34-pattern injection detector + 30-case `ai_security_v3.jsonl`, stabilization of `SOC_SYSTEM_PROMPT` & `RAG_RERANK_ENABLED=true`, and stale deleted-doc vector cleanup.
- **Phase 13:** Full 3-container Docker Compose live deployment (`8/8` deps `healthy`), non-root named-volume ownership, persistent `onnx_cache` volume, live Workflows A–K verification, and fresh backup/restore drill.
- **Phase 14:** Repeatable lifecycle scripts (`preflight_check.ps1`, `start_stack.ps1`, `stop_stack.ps1`, `verify_stack_health.ps1`, `run_regression.ps1`), `.github/workflows/ci.yml`, Playwright scaffolding, and 15-step demo walkthrough.
- **Phase 15:** `@playwright/test 1.66.1` (reusing system Edge), live E2E (`4 passed, 3 skipped`) + 2 real screenshots, `POST /auth/change-password`, `POST /admin/users/{id}/reset-password`, interactive `scripts/rotate_user_password.py`, `AdminPage.tsx` `useAuth()` sync fix, 2 CI YAML syntax fixes, and `pip-audit` remediation of `setuptools` & `pytest`.
- **Phase 16:** Truthful dashboard `current_phase` and `ai_experiment_status` (`no_active_comparison`), refreshed structured documentation (`docs/architecture/`, `docs/deployment/`, `docs/user-guides/`, `docs/research/`, `docs/phase16/`), 10 verified Mermaid architecture diagrams, `CONTRIBUTING.md`, `SECURITY.md`, `CHANGELOG.md`, polished `README.md`, and complete portfolio package (project pitch, CV entry, LinkedIn post, 5–8 min demo script).

### Fixed
- Fixed stale `Current Phase` (`Phase 12`) and `A/B AI Experiment` (`PENDING`) indicators on the Overview dashboard.
- Fixed `scripts/rotate_user_password.py`, `backend/app/api/system.py` import sorting, and `test_health.py` assertions.
