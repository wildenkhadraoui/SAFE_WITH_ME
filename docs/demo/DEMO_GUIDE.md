# SAFE_WITH_ME — Live Demo Package & Narration Guide

## What Is Included

| File | Purpose |
| --- | --- |
| [SAFE_WITH_ME_Full_Demo_5min.webm](./SAFE_WITH_ME_Full_Demo_5min.webm) | **Full ~5 min 30 sec HD (`1280×720`) walkthrough** covering all 16 modules slowly, Wazuh event filter & raw JSON, VirusTotal/AbuseIPDB/OTX + synthetic IOC lookup, hybrid RAG search, **live typed Ollama `qwen2.5:1.5b` chat query & real response**, Datasets, AI Model Lab, Integrations, Settings & immutable Audit Logs |
| [SAFE_WITH_ME_Live_Demo.webm](./SAFE_WITH_ME_Live_Demo.webm) | Shorter ~1.5 min quick-highlight HD walkthrough |
| [record_demo.mjs](../../scripts/record_demo.mjs) | Repeatable Playwright script to re-record the demo anytime (reads `SWM_USER`/`SWM_PASS` from env vars — zero hardcoded passwords) |
| [SAFE_WITH_ME_Complete_Technical_Report.pdf](../SAFE_WITH_ME_Complete_Technical_Report.pdf) | Printable technical & functionality report with full live screenshot gallery |

---

## Video Chapter Breakdown (Companion Narration)

1. **`01 / 10` — Zero-Trust Overview & Live Health Probe:** Open unauthenticated Overview, click **Check Dependencies**, confirm `8/8 HEALTHY` (PostgreSQL, Ollama `qwen2.5:1.5b`, ChromaDB, CPU ONNX embeddings), `Autonomous Response: Disabled`, `Simulation Only`.
2. **`02 / 10` — Authentication & RBAC:** Sign in via Administration (`bcrypt` cost 12, SHA-256 opaque session token, brute-force lockout & rate limiting).
3. **`03 / 10` — Comprehensive Dark SIEM Dashboard:** Walk through glowing severity KPI cards (`Critical/High/Medium/Low`), Active Alerts, Alerts Over Time, Severity Donut, Top Offenses, Recent Incidents, Log Timeline, and explicit `SYNTHETIC` tags.
4. **`04 / 10` — Telemetry Ingestion & Normalization:** Open **Events Explorer** and click an event row to show the preserved raw payload drawer (Suricata, Sysmon, Linux `auth.log`, Wazuh + SHA-256 deduplication).
5. **`05 / 10` — Detection & Deduplicated Alerts:** Open **Alerts** and inspect an alert's evidence, detection rule explanation, MITRE mapping, and risk breakdown.
6. **`06 / 10` — Explainable EGAP Risk Scoring:** Open **Risk Analysis** and click **Compute Explainable Score** to demonstrate the transparent 0–100 interactive simulator.
7. **`07 / 10` — Incident Lifecycle & Simulated Response:** Open an incident case showing chronological timeline, analyst notes, and strictly **`SIMULATED`** human-approved response actions.
8. **`08 / 10` — Hybrid RAG Knowledge Base:** Search `"SSH brute force mitigation"` across `49` ChromaDB vectors using CPU ONNX `all-MiniLM-L6-v2`.
9. **`09 / 10` — Local AI Security Analyst (`qwen2.5:1.5b`):** Open a real persisted alert analysis separating **Observed Evidence**, **AI Interpretation**, **Uncertainty**, and **Human-Reviewed Next Steps**.
10. **`10 / 10` — AI Model Laboratory & Guardrails:** Review RAG ablation (`10%→0%` hallucination, `70%→85%` evidence), Security v3 (`26/26` caught, `0%` benign FP), Settings guardrails, and clean sign-out.

---

## Re-Record the Demo Video Yourself

```powershell
# Make sure the Docker Compose stack is running at http://127.0.0.1:3000
$env:SWM_USER = "wilden"
$env:SWM_PASS = "<your_password>"
node scripts/record_demo.mjs
Remove-Item Env:SWM_USER, Env:SWM_PASS
```
