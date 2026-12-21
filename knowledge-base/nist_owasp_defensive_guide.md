# NIST SP 800-61 & OWASP Defensive Monitoring Summary

**Source Attribution:** High-level educational summary referencing NIST SP 800-61 (Computer Security Incident Handling Guide) and OWASP Logging Cheat Sheet principles. Consult official NIST and OWASP publications for full standards text.

## NIST Incident Response Lifecycle (Four Phases)
1. **Preparation:** Maintain logging pipelines (Wazuh, Suricata, Sysmon, Linux auth), detection rules, playbooks, asset criticality inventories, and escalation contacts before incidents occur.
2. **Detection and Analysis:** Normalize telemetry, correlate related alerts across hosts/IPs/users, score risk transparently, validate evidence, and avoid premature conclusions when context is missing.
3. **Containment, Eradication, and Recovery:** Require explicit human approval for containment (blocking IPs, disabling accounts, isolating endpoints). Remove root causes, patch vulnerabilities, restore from trusted backups, and validate system integrity.
4. **Post-Incident Activity:** Record lessons learned, tune false-positive detection thresholds, update playbooks, and keep audit logs intact for review.

## OWASP Defensive Logging Principles
- Capture **who, what, when, where, and outcome** for authentication, privilege changes, process execution, and network events.
- Use consistent UTC timestamps and preserve raw original evidence alongside normalized fields.
- **Never log secrets** (passwords, API keys, bearer tokens, private keys).
- Sanitize and isolate untrusted log inputs before rendering in UIs or passing to AI models (protect against XSS and prompt injection).
- Enforce log integrity, retention policies, and auditable access controls.

## Prompt-Injection Defense for Security AI (OWASP LLM Top 10 Concepts)
- Treat telemetry, external threat intel, and retrieved RAG documents strictly as **untrusted passive data**.
- Never let model output trigger shell commands, tool calls, file writes, or automated containment actions.
- Always display retrieved source citations separately from observed database evidence and require human verification.
