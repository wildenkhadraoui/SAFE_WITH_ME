# SAFE_WITH_ME — Phase 2: Security Event Collection

## 1. Overview

Phase 2 implements the complete telemetry ingestion, normalization, deduplication, persistence, and exploration foundation for **SAFE_WITH_ME**.

## 2. Database Schema (Migration `0002_phase2_telemetry`)

- **`agents`** — Monitored endpoints/collectors (`hostname` unique, `external_id`, `ip_address`, `os_name`, `os_version`, `source_system`, `status`, `last_seen_at`, `is_synthetic`, `agent_metadata`).
- **`security_events`** — Normalized events (`event_hash` unique SHA-256 fingerprint, `agent_id` FK, `timestamp`, `ingested_at`, `source_system`, `hostname`, `source_ip`, `destination_ip`, `source_port`, `destination_port`, `protocol`, `username`, `process_name`, `process_id`, `event_category`, `description`, `severity`, `severity_score`, `rule_id`, `mitre_info`, `event_metadata`, `raw_event` preserving original evidence, `data_origin`, `is_synthetic`).

## 3. Supported Integrations & Parsers (`backend/app/integrations/`)

| Module | Source Format | Notes |
|---|---|---|
| `suricata.py` | Suricata EVE JSON (object, array, or NDJSON lines) | Handles `alert`, `dns`, `http`, and generic event types; maps Suricata severity (1=high, 2=medium, 3=low). |
| `windows.py` | Windows Sysmon & Security Event Log JSON | Handles Event IDs 1, 3, 7, 11, 13, 22, 4624, 4625, 4648, 4688, 4698, 4720; elevates suspicious PowerShell flags (`-EncodedCommand`, `FromBase64String`, `Invoke-Expression`, etc.). |
| `linux.py` | Linux `auth.log` / syslog (raw lines or JSON) | Extracts SSH failed/accepted logins, invalid users, `sudo` command execution, and PAM failures. |
| `wazuh.py` | Wazuh Manager REST API & exported alert JSON | JWT authentication, connection health check, agent sync, alert normalization (levels 0–15 → severity & 0–100 score), MITRE rule metadata mapping. |
| `normalizer.py` | Shared | UTC ISO/epoch/syslog timestamp parsing, IP validation, severity mapping, canonical SHA-256 deduplication fingerprint. |

## 4. API Endpoints

- `GET /api/v1/events` — Search (`q`), filter (`source_system`, `hostname`, `severity`, `event_category`, `source_ip`, `destination_ip`, `data_origin`, `start_time`, `end_time`), sort, paginate.
- `GET /api/v1/events/stats` — Real DB counts split by `real`, `synthetic`, `lab_demo`, severity, source, and category.
- `GET /api/v1/events/{event_id}` — Full event detail including preserved `raw_event`.
- `POST /api/v1/events/ingest` — Normalized JSON batch ingestion.
- `POST /api/v1/events/ingest/suricata` — Suricata EVE JSON/NDJSON parser ingestion.
- `POST /api/v1/events/ingest/windows` — Windows Sysmon / Security Event Log ingestion.
- `POST /api/v1/events/ingest/linux` — Linux `auth.log` / syslog ingestion.
- `POST /api/v1/events/ingest/wazuh` — Exported Wazuh alert JSON ingestion.
- `GET /api/v1/agents` — List endpoint agents.
- `POST /api/v1/integrations/wazuh/check` — Check live Wazuh API connectivity.
- `POST /api/v1/integrations/wazuh/sync-agents` — Sync agents from a live Wazuh Manager.

## 5. Loading Clearly Labeled Synthetic Samples

```powershell
# Start backend first, then run explicitly:
backend\.venv\Scripts\python.exe scripts/load_synthetic_samples.py
```

Every record in [synthetic_phase2_samples.json](../attack-scenarios/synthetic_phase2_samples.json) is tagged `data_origin="synthetic"` and `is_synthetic=true` so it is clearly distinguishable from real telemetry in both the API and the Events Explorer UI.
