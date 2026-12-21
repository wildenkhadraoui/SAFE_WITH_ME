# SAFE_WITH_ME — AI Security Analyst User & API Guide

## 1. Capabilities

Open **AI Security Analyst** in the SAFE_WITH_ME sidebar to:

- **General SOC Chat:** Ask defensive cybersecurity questions or query live database overview counts.
- **Event Explanation:** Select any persisted event (Suricata, Windows Sysmon/Security, Linux, Wazuh) for evidence-based analysis.
- **Alert Analysis:** Inspect the rule that triggered, supporting events, MITRE ATT&CK mappings, and EGAP risk score contributions.
- **Incident Summary:** Summarize a correlated incident timeline, shared indicators, and follow-up investigation questions.
- **Risk Breakdown Explanation:** Explain each weighted EGAP factor without inventing missing values.
- **Conversation History:** Reload or delete saved investigation sessions persisted in PostgreSQL.

## 2. REST API Endpoints (`/api/v1/ai`)

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/v1/ai/health` | Ollama connectivity, status, and active model info |
| `GET` | `/api/v1/ai/models` | List locally installed Ollama models |
| `POST` | `/api/v1/ai/chat` | General SOC chat (optional platform DB context) |
| `POST` | `/api/v1/ai/explain/event/{event_id}` | Explain a specific security event |
| `POST` | `/api/v1/ai/analyze/alert/{alert_id}` | Analyze a detection alert |
| `POST` | `/api/v1/ai/summarize/incident/{incident_id}` | Summarize a correlated incident |
| `POST` | `/api/v1/ai/explain/risk` | Explain EGAP risk breakdown (`alert` or `incident`) |
| `GET` | `/api/v1/ai/conversations` | List saved sessions |
| `GET` | `/api/v1/ai/conversations/{id}` | Retrieve full message history |
| `DELETE` | `/api/v1/ai/conversations/{id}` | Delete a saved session |

## 3. Known Limitations

- **`qwen2.5:1.5b` is a compact 1.5B parameter model:** It is fast and runs locally on low VRAM, but can occasionally oversimplify complex multi-stage attacks or produce prose instead of strict JSON (handled safely by `response_validator.py`).
- **No RAG yet (Phase 5):** Answers rely on database context and pretrained weights; external playbooks/documentation retrieval will be added in Phase 5.
- **No autonomous actions:** Suggestions must always be reviewed and executed manually by an authorized analyst.
