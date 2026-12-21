# SSH Brute-Force Investigation Playbook

**Source Type:** SAFE_WITH_ME Defensive Playbook (internal project guidance)  
**Related MITRE ATT&CK:** T1110 (Brute Force), T1110.001 (Password Guessing), T1078 (Valid Accounts)  
**Related SAFE_WITH_ME Rule:** `RULE-SSH-BRUTE-FORCE`

## Detection Indicators
- Multiple `ssh_auth_failure` or `ssh_invalid_user` events from the same `source_ip` targeting the same `hostname` within the configured time window (default 15 minutes).
- **High-priority escalation:** A subsequent `ssh_auth_success` event from the exact same `source_ip` on the same `hostname` shortly after repeated failures (`followup_success_observed: true`).

## Analyst Investigation Checklist (Human-Reviewed)
1. Confirm the source IP reputation in the local IOC store and optional threat intelligence providers before acting.
2. Verify whether the targeted username exists on the host (`root`, `admin`, service accounts, or valid user accounts).
3. Compare timestamps against known scheduled automation, CI/CD jobs, vulnerability scanners, or misconfigured monitoring scripts.
4. Check `auth.log` / `journalctl -u ssh` for any accepted login, new SSH keys (`~/.ssh/authorized_keys`), or subsequent `sudo` commands (`RULE-PRIVILEGE-SUDO`).
5. Review whether the event originates from `real` telemetry or `synthetic` demonstration data.

## Defensive Mitigations
- Disable password authentication and enforce SSH key-based authentication where operationally feasible.
- Restrict SSH port 22 exposure via firewall allowlists, VPN, or bastion hosts.
- Disable direct root SSH login (`PermitRootLogin no`).
- Deploy rate limiting / fail2ban policies approved by infrastructure owners.
- Rotate credentials and review session activity if a successful login followed failed attempts.

## False-Positive Considerations
- Stale SSH keys in automated scripts, expired service credentials, or authorized internal scanning frequently trigger bursts of failed authentication logs.
