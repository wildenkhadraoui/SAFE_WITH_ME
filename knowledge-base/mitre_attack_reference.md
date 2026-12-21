# MITRE ATT&CK Enterprise Reference Summary (SAFE_WITH_ME Subset)

**Source Attribution:** Informational summary aligned with MITRE ATT&CK Enterprise (https://attack.mitre.org/). Refer to the official MITRE ATT&CK site for complete, authoritative updates.

## T1110 — Brute Force (Credential Access)
- **Sub-technique:** T1110.001 (Password Guessing).
- **Detection:** Repeated authentication failures (`sshd`, Windows Event ID 4625) from a single source IP or against privileged accounts.
- **Mitigation:** Multi-factor authentication, account lockout tuning, SSH key-only auth, network allowlisting.

## T1046 — Network Service Discovery (Discovery)
- **Detection:** Suricata IDS port/service scan alerts and abnormal connection fan-out.
- **Mitigation:** Network segmentation, minimal exposed services, firewall filtering, disabling unused ports.

## T1059.001 — PowerShell (Execution)
- **Detection:** Sysmon Event ID 1 / Windows Event ID 4688 matching encoded, hidden, or download-cradle flags; Script Block Logging (4104).
- **Mitigation:** Execution policy controls, Constrained Language Mode, code signing, least privilege.

## T1071 — Application Layer Protocol (Command and Control)
- **Detection:** IDS trojan/beacon signatures, local IOC matches for known C2 IPs/domains/URLs, anomalous periodic outbound connections.
- **Mitigation:** Egress filtering, network intrusion prevention, proxy inspection where legally authorized.

## T1565.001 — Stored Data Manipulation (Impact)
- **Detection:** File integrity monitoring (Sysmon Event ID 11, Wazuh syscheck) on critical system or configuration paths.
- **Mitigation:** Immutable backups, file permissions hardening, change-management verification.

## T1548.003 — Sudo and Sudo Caching (Privilege Escalation)
- **Detection:** Linux `sudo` audit/auth logs (`COMMAND=`) showing unexpected user-to-root commands.
- **Mitigation:** Strict `sudoers` scoping, disable `NOPASSWD` where unneeded, monitor privileged sessions.

## T1078 — Valid Accounts (Defense Evasion / Initial Access)
- **Detection:** Logons from unexpected source IPs, unusual hours, or immediately following brute-force failures.
- **Mitigation:** MFA, privileged access management, credential hygiene, session anomaly review.
