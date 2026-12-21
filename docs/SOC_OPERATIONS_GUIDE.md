# SAFE_WITH_ME — SOC Operations Guide

## 1. Daily Analyst Workflow

1. **Authenticate:** Sign in via the sidebar (**Sign in (RBAC enforced)** → Administration) so your bearer session token is attached automatically to all API calls via `apiFetch()`.
2. **Check Integrations Health:** Open **Integrations** (`GET /api/v1/operations/integrations`) to confirm real status for Wazuh, telemetry parsers, Ollama (`qwen2.5:1.5b`), ChromaDB (`all-MiniLM-L6-v2` ONNX CPU), and optional threat intelligence APIs.
3. **Review Telemetry & Run Detections:** In **Events Explorer**, confirm incoming events carry accurate origin badges (`real`, `synthetic`, or `public_benchmark`). On **Alerts**, click **Evaluate Rules** to run the rule engine.
4. **Bulk Alert Triage:** Select multiple alert rows using the checkboxes on **Alerts** and apply a bulk status change (`investigating`, `resolved`, `false_positive`) via `POST /api/v1/alerts/bulk-status`. Every modified alert records an `alert.bulk_status_update` audit log entry.
5. **Correlate & Promote:** On **Correlation**, run clustering and click **Promote to Incident Case** for multi-alert clusters requiring investigation.
6. **Investigate & Simulate Response:** Manage lifecycle, timeline, notes, evidence, advisory AI summaries, and strictly **SIMULATED** response actions on the **Incidents** page.
7. **Review Settings & Export Reports:** Open **Settings** to inspect your active RBAC permissions, non-secret AI/RAG/security config, and export sanitized SOC operational summary reports (`JSON` / `CSV`).

## 2. Role-Based Operations Summary

| Capability | Viewer | SOC Analyst | Security Engineer | Administrator |
| --- | --- | --- | --- | --- |
| Read events, alerts, incidents, integrations, reports | Yes | Yes | Yes | Yes |
| Triage / bulk-update alerts | No | Yes | Yes | Yes |
| Create/update incidents, notes, evidence | No | Yes | Yes | Yes |
| Request/decide **SIMULATED** response actions | No | Yes | Yes | Yes |
| Request advisory AI summaries | No | Yes | Yes | Yes |
| View admin-only security thresholds (rate limits, TTL, lockout) | Redacted | Redacted | Redacted | Yes |
| Manage users, approve accounts, revoke sessions, view audit logs | No | No | No | Yes |

## 3. Caching & Operational Performance

To avoid blocking UI requests on repeated local HTTP probes, `GET /api/v1/operations/integrations` caches the Ollama `/api/tags` probe for **15 seconds** (`_OLLAMA_CACHE` in `backend/app/api/operations.py`), eliminating the uncached `~2.57s` probe overhead observed in Phase 9.

## 4. Reporting & Export Safety

- `GET /api/v1/operations/reports/summary`: Live aggregated database counts (events, alerts by severity, enabled rules, correlated & managed incidents, simulated actions, IOCs, RAG documents, datasets).
- `GET /api/v1/operations/reports/export?format=json|csv`: Downloadable report sanitized with `sanitize_csv_cell()` (CWE-1236 protection).
- No fabricated metrics are ever emitted; offline or unconfigured sources report honest status values.
