# SAFE_WITH_ME — Portfolio Demonstration Scenario

A reproducible 15-step end-to-end defensive SOC walkthrough using synthetic telemetry only (no external attacks, no autonomous actions).

| Step | User Action | UI / Display | Backend / DB Entities | Security Controls | Success Evidence |
| --- | --- | --- | --- | --- | --- |
| 1 | Open **Administration** → Sign in as admin | Role-aware sidebar, user badge | `POST /api/v1/auth/login` → `user_sessions`, `audit_logs` | `bcrypt(12)`, rate limit, lockout, SHA-256 token | `auth.login` audit row, user badge visible |
| 2 | Open **Overview** → Click **Check Dependencies** | Live metrics + 8/8 `healthy` dependency cards | `GET /api/v1/system/status`, `/health/dependencies` | 15s TTL cache, no secrets | All 8 deps show `healthy` |
| 3 | Open **Events Explorer** → Ingest synthetic SSH/Suricata/Windows logs | Origin badge `synthetic` | `POST /api/v1/events/ingest/*` → `security_events` | Auth `events:ingest`, SHA-256 dedup | Duplicate count skipped on re-ingest |
| 4 | Inspect normalized event row | Raw evidence drawer | `GET /api/v1/events/{id}` | Auth `events:read`, raw JSON preserved | Fields + raw payload displayed |
| 5 | Open **Alerts** → Click **Evaluate Rules** | Deduplicated alerts, severity badges | `POST /api/v1/detection/run` → `alerts` | Auth `alerts:investigate`, audit log | Alert created with risk score |
| 6 | Inspect alert MITRE ATT&CK tags | `T1110.001`, `T1059.001`, etc. | `mitre_techniques` catalog | Only verified MITRE IDs | Technique name/tactic shown |
| 7 | Select alerts → Apply bulk status `investigating` | Bulk triage bar | `POST /api/v1/alerts/bulk-status` | Per-alert audit logging | `alert.bulk_status_update` rows |
| 8 | Open **Correlation** → Click **Run Correlation** | Grouped cluster + reason | `POST /api/v1/correlation/run` → `correlated_incidents` | Origin isolation (real ≠ synthetic) | Explainable cluster created |
| 9 | Click **Promote to Incident Case** | New case in **Incidents** | `POST /api/v1/incidents/from-correlation/{id}` → `incident_cases` | RBAC `incidents:manage` | Linked alerts/MITRE copied |
| 10 | Open **Incidents** → Click **AI Summarize** | Advisory AI summary card | `POST /api/v1/incidents/{id}/ai-summarize` → Ollama `qwen2.5:1.5b` | Compact v2 prompt, `<untrusted_*>` tags | `human_review_required: true` |
| 11 | Open **Knowledge Base** → Search `T1110.001` | Ranked chunks + `[filename]` | `POST /api/v1/rag/search` (`hybrid+rerank`) | Deleted-doc stale-vector guard | `retrieval_mode: "hybrid+rerank"` |
| 12 | Post analyst note + attach evidence | Timeline (`system`/`analyst`/`ai`) | `POST /notes`, `POST /evidence` → `incident_activities` | RBAC + CWE-1236 safe export | Chronological provenance badges |
| 13 | Request `block_ip` → Click **Approve (Sim)** | Explicit `SIMULATED` banner | `POST /response-actions` + `/decision` → `response_actions` | Zero OS execution, `409` on double decision | `status=approved_simulated`, `is_simulated=true` |
| 14 | Open **Administration** → **Audit Logs** | Immutable action history | `GET /api/v1/admin/audit-logs` | Admin `audit:read`, zero secrets | All actions recorded with actor |
| 15 | Open **AI Model Laboratory** | Phase 7 + 12 history, RAG sweep, Security v3 | `GET /api/v1/ai/evaluation/*` | Append-only history, safe CSV/JSON export | Real measured tables + exports |
