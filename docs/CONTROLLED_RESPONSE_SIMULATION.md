# SAFE_WITH_ME — Controlled Response Simulation

## 1. Purpose & Safety Invariant

SAFE_WITH_ME supports defensive incident response **tabletop simulation and approval workflows** without executing any real operating-system, EDR, identity-directory, or network-firewall commands.

Hard-coded invariants enforced across configuration, database models, API routes, and UI:

- `ENABLE_AUTONOMOUS_RESPONSE=false`
- `RESPONSE_SIMULATION_MODE=true`
- Every `ResponseAction` row persists `is_simulated = True` and `execution_mode = "SIMULATED"`.
- Zero `subprocess`, shell execution, SSH, or firewall API calls exist in the response module.
- AI recommendations are strictly advisory and can never trigger even a simulated action autonomously.

## 2. Supported Simulated Action Types

| `action_type` | Simulated Result Text |
| --- | --- |
| `isolate_account` | `SIMULATED: Account session quarantine ticket queued. No real identity directory was modified.` |
| `contain_host` | `SIMULATED: Endpoint network-isolation policy staged. No host firewall or EDR action was executed.` |
| `block_ip` | `SIMULATED: Perimeter blocklist entry drafted for human firewall review. No traffic was blocked.` |
| `preserve_evidence` | `SIMULATED: Forensic snapshot request recorded in audit trail. No disk/memory acquisition executed.` |
| `escalate` | `SIMULATED: Tier-2 SOC escalation notification logged. No external paging system was triggered.` |

## 3. Approval Workflow

1. **Request (`pending_approval`):** An authorized analyst (`incidents:manage`) submits `POST /api/v1/incidents/{incident_id}/response-actions` with `action_type`, `target`, and `reason`. Audit log: `response_sim.request`.
2. **Human Decision (`approve` / `reject`):** An authorized analyst submits `POST /api/v1/incidents/{incident_id}/response-actions/{action_id}/decision`.
   - `approve` → `status = "approved_simulated"`, `approved_by = actor.username`, `approved_at = UTC now`, deterministic simulated outcome recorded. Audit log: `response_sim.approve`.
   - `reject` → `status = "rejected"`, `approved_by = actor.username`, rejection note recorded. Audit log: `response_sim.reject`.
3. **Immutability:** Attempting a second decision on an already-finalized action returns **HTTP 409 Conflict**.
4. **Visibility:** Every request and decision appends a `[SIMULATED]` entry to the incident's chronological timeline (`source_type="analyst"`, `activity_type="response_simulation"`).
