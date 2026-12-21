# SAFE_WITH_ME — Integrations Guide

## 1. Design Principles

- **Honest Health Only:** An integration is never marked healthy/connected unless its actual runtime availability or configuration was verified.
- **Zero Credential Exposure:** API keys, passwords, and tokens are read strictly server-side from `.env` and are never returned by `/api/v1/operations/integrations`.
- **Optional External Services:** Core detection, telemetry parsing, incident management, RAG retrieval, and local AI operate offline without any paid cloud API key.

## 2. Supported Integrations

| Integration | Category | Configuration | Runtime Verification |
| --- | --- | --- | --- |
| **Wazuh SIEM** | SIEM | `WAZUH_ENABLED`, `WAZUH_API_URL`, `WAZUH_API_USER`, `WAZUH_API_PASSWORD` | `WazuhClient.check_health()` — reports `not_configured` if env vars are absent. |
| **Suricata IDS (EVE JSON Parser)** | Telemetry Parser | Built-in (`POST /api/v1/events/ingest/suricata`) | In-process parser ready + live ingested event count from DB. |
| **Windows Sysmon & Security Parser** | Telemetry Parser | Built-in (`POST /api/v1/events/ingest/windows`) | In-process parser ready + live ingested event count from DB. |
| **Linux auth.log / Syslog Parser** | Telemetry Parser | Built-in (`POST /api/v1/events/ingest/linux`) | In-process parser ready + live ingested event count from DB. |
| **Ollama Local AI (`qwen2.5:1.5b`)** | Local AI | `AI_ENABLED`, `OLLAMA_BASE_URL`, `BASE_MODEL_NAME` | 15s TTL cached HTTP check against `/api/tags`. |
| **ChromaDB + all-MiniLM-L6-v2 (ONNX CPU)** | RAG Vector Store | `RAG_ENABLED`, `CHROMA_PERSIST_DIR`, `EMBEDDING_MODEL_NAME` | Live `RAGService.get_health()` check across vector store and DB chunks. |
| **Local IOC Database** | Threat Intelligence | Built-in | Always active offline (IP, domain, URL, hash matching). |
| **VirusTotal / AbuseIPDB / AlienVault OTX** | Threat Intelligence | Optional `VIRUSTOTAL_API_KEY`, `ABUSEIPDB_API_KEY`, `OTX_API_KEY` | Shows `not_configured` when server-side keys are missing; never fabricates reputation scores. |

## 3. Troubleshooting

- **Wazuh shows `not_configured`:** Add `WAZUH_API_URL`, `WAZUH_API_USER`, and `WAZUH_API_PASSWORD` to `.env` (never commit `.env` to Git) and restart the backend.
- **Ollama unreachable:** Verify the local Ollama service is running at `http://localhost:11434` and that `qwen2.5:1.5b` is installed (`ollama list`). Do not expose port `11434` publicly.
- **Threat intelligence providers show `not_configured`:** Expected for offline/educational installations; local IOC matching remains fully operational.
