# SAFE_WITH_ME — Incident Response Guide (Simulation-Only)

Full operational details remain in [INCIDENT_RESPONSE_GUIDE.md](../INCIDENT_RESPONSE_GUIDE.md) and [CONTROLLED_RESPONSE_SIMULATION.md](../CONTROLLED_RESPONSE_SIMULATION.md).

1. **Open / Promote Incident:** Create a manual case or promote a correlated incident from **Correlation** / **Incidents**.
2. **Investigate:** Assign an owner, record structured notes and evidence items, review the chronological timeline (system events clearly separated from human actions), and request an advisory AI incident summary.
3. **Request Simulated Response:** Submit a proposed action (`isolate_account`, `contain_host`, `block_ip`, `preserve_evidence`, `escalate`). **No real OS or network action ever occurs.**
4. **Human Approval Gate:** An authorized user approves or rejects the proposal. Double-decisions are blocked with HTTP `409 Conflict`. All entries are permanently marked `SIMULATED` and audited.
5. **Close & Export:** Record resolution notes, move status to `resolved`/`closed`, and export sanitized JSON/CSV reports (CWE-1236 protected).
