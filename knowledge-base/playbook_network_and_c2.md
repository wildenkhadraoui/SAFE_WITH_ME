# Network Scanning & Suspicious C2 Communication Playbook

**Source Type:** SAFE_WITH_ME Defensive Playbook (internal project guidance)  
**Related MITRE ATT&CK:** T1046 (Network Service Discovery), T1071 (Application Layer Protocol)  
**Related SAFE_WITH_ME Rules:** `RULE-NETWORK-SCAN`, `RULE-SUSPICIOUS-NETWORK`

## Network Scanning (T1046)
### Key Evidence
- Suricata EVE JSON `alert` signatures referencing `scan`, `recon`, `nmap`, `probe`, or `Attempted Information Leak`.
- Repeated connection attempts from a single `src_ip` across sensitive destination ports (`22`, `445`, `3389`, `5432`, `8080`).

### Investigation Steps
1. Verify whether `src_ip` belongs to an authorized internal vulnerability scanner or asset inventory tool.
2. Check whether scanning alerts correlate with authentication failures (`RULE-SSH-BRUTE-FORCE`, `RULE-WINDOWS-FAILED-LOGON`) on the same target host within the correlation window.
3. Inspect `flow` metrics (`pkts_toserver`, `bytes_toserver`) and `alert_action` (`allowed` vs `blocked`).

## Suspicious Network / C2 Communication (T1071)
### Key Evidence
- IDS alerts referencing `c2`, `beacon`, `trojan`, `malware`, or `botnet`.
- Exact indicator matches against the local SAFE_WITH_ME Threat Intelligence database (IP, domain, URL, or file hash).

### Investigation Steps
1. Check IOC provenance, `source`, `confidence`, `severity`, and whether the IOC is flagged `is_synthetic: true`.
2. Correlate destination IP/port with endpoint process creation (Sysmon Event ID 1/3) to identify the initiating binary.
3. Do **not** assume a single keyword match proves compromise; verify packet timing, TLS/DNS context, and host telemetry.
4. Any network blocking or endpoint isolation must be approved and executed manually by authorized personnel (never autonomously by AI).

## Defensive Mitigations
- Segment management and database networks from untrusted subnets.
- Maintain strict egress filtering and DNS monitoring.
- Regularly expire stale threat indicators to reduce false positives.
