# SAFE_WITH_ME — Phase 13 End-to-End Test Report

**Date:** 2026-12-21  
**Target:** Live 3-container Docker Compose stack (`http://127.0.0.1:8000`, `http://127.0.0.1:3000`) + live PostgreSQL + live Ollama `qwen2.5:1.5b` + live ChromaDB & CPU ONNX `all-MiniLM-L6-v2`

## 1. Workflow Results (A–K)

| Workflow | Status | Live Evidence |
| --- | --- | --- |
| **A. Dashboard / Health** | **PASS** | `health: 200 ok`, `ready: 200 ready`, `deps: 8/8 healthy`, cached hit `4.14 ms` |
| **B. Telemetry (Win/Linux/Suricata)** | **PASS** | `events.ingest` audit count = `12`; `security_events` grew from `9` → `15` (existing records intact) |
| **C. Detection & Alert Triage** | **PASS** | `detection.run` = `3`, `alert.status_update` = `1`, `alerts` grew from `6` → `9` |
| **D. Correlation & Promote** | **PASS** | `correlation.run` = `3`, `incident.promote` = `1`, `correlated_incidents` grew from `3` → `5` |
| **E. Incident Management** | **PASS** | `incident.create=4`, `incident.update=3`, `incident.note=1`, `incident.evidence_add=1`, `incident_cases=5`, `incident_activities=13` |
| **F. AI Analyst (Live Ollama)** | **PASS** | `qwen2.5:1.5b`, `fallback_used=false`, `parsed_json=true`, `citations_count=1` (`["p13_ssh_playbook.md"]`), `human_review_required=true`, `7,778.85 ms` |
| **G. Knowledge Base / RAG** | **PASS** | `upload=201`, `found_before_delete=true`, `retrieval_mode="hybrid+rerank"`, `rag_hybrid_search=43.73 ms`, `delete=204`, `found_after_delete=false` |
| **H. Dataset Engineering** | **PASS** | `GET /api/v1/datasets/catalog` → `10` entries |
| **I. AI Model Laboratory** | **PASS** | `experiments_count=6` (Phase 7 + Phase 12 append-only), `rag_opt_status="completed"`, `sec_v3_status="completed"`, `exp_csv_status=200` |
| **J. Integrations & Settings** | **PASS** | `integrations_count=10`, `analyst_rate_limit_redacted=true`, `admin_autonomous_disabled=true`, `admin_sim_mode=true`, `no_secret_in_settings=true` |
| **K. Response Simulation** | **PASS** | PostgreSQL row verified: `block_ip | approved_simulated | is_simulated=t | execution_mode=SIMULATED | requested_by=p13_admin | approved_by=p13_admin` |

## 2. Live Latency Measurements

| Operation | Measured Latency |
| --- | --- |
| `GET /api/v1/health` | `14.96 ms` |
| `GET /api/v1/health/dependencies` (cold / cached) | `998.61 ms` / **`4.14 ms`** |
| `GET /api/v1/events?page_size=20` | `20.74 ms` |
| `GET /api/v1/alerts?page_size=20` | `16.84 ms` |
| `GET /api/v1/incidents?page_size=20` | `15.75 ms` |
| `POST /api/v1/rag/search` (`hybrid+rerank`, `top_k=3`) | `43.73 ms` |
| `POST /api/v1/rag/chat` (live `qwen2.5:1.5b` + RAG) | `7,778.85 ms` |
| Container Restart Recovery (`safe_with_me_backend`) | `6,054 ms` |

## 3. Not Tested Note

- Manual click-through inside a desktop web browser was **NOT TESTED**; the served frontend bundle (`http://127.0.0.1:3000/`) returned `200 OK` with hardened Nginx headers, and all UI views/API flows are covered by `11/11` Vitest tests.
