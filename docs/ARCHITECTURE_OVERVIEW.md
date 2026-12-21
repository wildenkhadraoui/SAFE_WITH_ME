# SAFE_WITH_ME — System Architecture Overview (Phase 9)

**Full Title:** SAFE_WITH_ME — AI-Powered Security Operations and Threat Intelligence Platform  
**Status:** Phases 1–9 Implemented & Verified (Docker Desktop / PostgreSQL offline for live `0006`–`0007` apply)

```text
Security Telemetry (Suricata EVE, Windows Sysmon/EVTX, Linux auth.log, Wazuh JSON)
    │
    ▼
FastAPI Backend (127.0.0.1:8000) — Auth (bcrypt + SHA-256 sessions) & 4-Role RBAC
    ├── Event Normalization & SHA-256 Deduplication   (Phase 2)
    ├── Detection Engine (7 Rules), Alerts, Correlation, EGAP Risk, MITRE & Local TI  (Phase 3)
    ├── Local AI Analyst (Ollama qwen2.5:1.5b, Q4_K_M) + Guardrails & MITRE Allowlist (Phases 4, 7, 8)
    ├── RAG Knowledge Intelligence (ChromaDB 1.5.9 + ONNX all-MiniLM-L6-v2 CPU)       (Phase 5)
    ├── Dataset Intelligence (HF Catalog, Stratified Sampling, Rule Applicability)    (Phase 6)
    ├── AI Evaluation & Benchmarking (ai_eval_v1.jsonl, 21-case ai_security_v2.jsonl) (Phases 7–8)
    └── Immutable Audit Logs, Rate Limiting, Lockout & Security Headers               (Phase 8)
    │
    ▼
React + TypeScript + Vite Frontend (127.0.0.1:3000 / 5173)
    ├── Global AuthProvider + Centralized apiFetch() (401/403 handling + sessionStorage)
    ├── Role-Aware Navigation & Route-Level Code Splitting (React.lazy, 186 kB main entry)
    └── 13 Active Pages: Overview, Events, Rules, Alerts, Correlation, Risk, Threat Intel,
        MITRE ATT&CK, AI Analyst, Knowledge Base, Dataset Intelligence, AI Model Lab, Admin
```

## Persistence Layer (19 Tables at Alembic `0007_phase8_auth_rbac`)

- **PostgreSQL 16** (`postgres_data` volume): foundation, telemetry, detection, AI conversations, RAG metadata/chunks, dataset registry/records/evaluations, users/sessions.
- **ChromaDB** (`chroma_data` volume): persistent HNSW cosine vector index synced with `knowledge_chunks`.
- **Local Datasets & Uploads** (`dataset_data`, `uploads_data` volumes; `data/datasets/` gitignored).

## Key Safety & Security Invariants

1. `ENABLE_AUTONOMOUS_RESPONSE=false` and `RESPONSE_SIMULATION_MODE=true` at all times.
2. Zero secret/credential exposure in APIs, logs, or frontend bundles.
3. Real, `public_benchmark`, and `synthetic` records are strictly tagged and separated.
4. Untrusted telemetry/RAG content is isolated inside `<untrusted_evidence>` / `<untrusted_knowledge>` tags with 23-pattern server-side detection and MITRE catalog verification.
