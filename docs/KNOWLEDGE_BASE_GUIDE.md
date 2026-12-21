# SAFE_WITH_ME — Knowledge Base Guide

## 1. Bundled Defensive Knowledge Base (`knowledge-base/`)

Controlled, idempotent seeding (`POST /api/v1/rag/documents/seed` or **Seed Defensive KB** button in the UI) ingests:

| Source File / Origin | Source Type | Provenance / Notes |
|---|---|---|
| `playbook_ssh_brute_force.md` | `cyber_playbook` | Internal SAFE_WITH_ME defensive triage guide (T1110, T1110.001, T1078) |
| `playbook_suspicious_powershell.md` | `cyber_playbook` | Internal SAFE_WITH_ME PowerShell/Sysmon triage guide (T1059.001) |
| `playbook_network_and_c2.md` | `cyber_playbook` | Internal SAFE_WITH_ME scanning & C2 investigation guide (T1046, T1071) |
| `mitre_attack_reference.md` | `cyber_playbook` | Informational summary referencing https://attack.mitre.org/ |
| `nist_owasp_defensive_guide.md` | `cyber_playbook` | Educational summary referencing NIST SP 800-61 & OWASP Logging Cheat Sheet |
| `docs/EGAP_RISK_SCORING.md` | `project_docs` | SAFE_WITH_ME experimental risk scoring methodology |
| `docs/AI_ARCHITECTURE.md` | `project_docs` | SAFE_WITH_ME local AI architecture |
| `docs/PHASE2_EVENT_COLLECTION.md` | `project_docs` | SAFE_WITH_ME telemetry parsers & schema |
| `db://detection_rules` | `detection_rule` | Exported live catalog of enabled/disabled SAFE_WITH_ME rules |
| `https://attack.mitre.org/` | `mitre_attack` | Verified MITRE techniques currently mapped in PostgreSQL |

No external documents are fabricated or claimed as downloaded without explicit ingestion.

## 2. Supported Upload Formats

- `.pdf` (via `pypdf`, preserves page numbers)
- `.txt`
- `.md` / `.markdown` (preserves heading sections)
- `.docx` (via `python-docx`, preserves Heading styles)
- `.json` (object or array entries)
- `.csv` (grouped rows)

Maximum file size defaults to **15 MB** (`RAG_MAX_UPLOAD_MB`). Duplicate files are detected by SHA-256 content hash.

## 3. REST API Endpoints (`/api/v1/rag`)

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/v1/rag/health` | RAG, embedding model, and ChromaDB status |
| `GET` | `/api/v1/rag/stats` | Document & chunk counts by status and source type |
| `POST` | `/api/v1/rag/documents/upload` | Multipart upload, chunk, embed, and index |
| `POST` | `/api/v1/rag/documents/seed` | Idempotent seed of bundled defensive KB |
| `GET` | `/api/v1/rag/documents` | List/filter indexed documents |
| `GET` | `/api/v1/rag/documents/{id}` | Inspect document metadata and chunks |
| `DELETE` | `/api/v1/rag/documents/{id}` | Delete document from PostgreSQL & ChromaDB |
| `POST` | `/api/v1/rag/search` | Semantic, keyword, or hybrid retrieval |
| `POST` | `/api/v1/rag/chat` | RAG-enabled chat with citations via Ollama |
