# SAFE_WITH_ME — SOC Analyst Guide

1. **Events Explorer:** Filter by source (`suricata`, `windows`, `linux`, `wazuh`), severity, and data origin (`real` vs `synthetic`). Click any row to inspect preserved raw JSON/text.
2. **Detection Rules & Alerts:** Run detection evaluation on authorized events, inspect deduplicated alerts, review MITRE technique mappings, and perform single or bulk status triage (`open` → `investigating` → `closed`).
3. **Correlation & Risk:** Run Union-Find correlation with a configurable window (default 30 min). Inspect EGAP 0–100 score breakdowns (severity, repetition, confidence, correlated evidence, TI hits).
4. **AI Investigation:** Open **AI Security Analyst** to ask questions or analyze events/alerts/incidents. Always separate **Observed Evidence** from **AI Interpretation**, **Uncertainty**, and **Suggested Next Steps**.
5. **Knowledge Base:** Search indexed defensive playbooks/MITRE docs using hybrid retrieval (`alpha=0.50`) and verify every source citation.
