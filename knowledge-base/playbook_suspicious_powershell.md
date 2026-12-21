# Suspicious PowerShell Execution Triage Playbook

**Source Type:** SAFE_WITH_ME Defensive Playbook (internal project guidance)  
**Related MITRE ATT&CK:** T1059.001 (Command and Scripting Interpreter: PowerShell)  
**Related SAFE_WITH_ME Rule:** `RULE-SUSPICIOUS-POWERSHELL`

## Detection Indicators
- Windows Sysmon Event ID 1 (Process Create) or Security Event ID 4688 showing `powershell.exe` or `pwsh.exe` invoked with suspicious arguments such as:
  - `-EncodedCommand` / `-enc`
  - `FromBase64String`
  - `Invoke-Expression` / `IEX`
  - `DownloadString`
  - `-WindowStyle Hidden` / `-w hidden`
  - `-ExecutionPolicy Bypass`

## Analyst Investigation Checklist (Human-Reviewed)
1. Identify the parent process (`ParentImage` / `ParentProcessName`) — Office apps, browsers, `wscript.exe`, or `cmd.exe` spawning encoded PowerShell merit closer review than known admin consoles.
2. Decode Base64 `-EncodedCommand` strings **offline in a safe, isolated viewer** — never execute unknown scripts directly.
3. Inspect the associated user account (`User` / `TargetUserName`), hostname, and timestamp to verify whether administrative activity was expected.
4. Check for correlated network connections (Sysmon Event ID 3), DNS queries (Event ID 22), or newly created files (Event ID 11) and scheduled tasks (Event ID 4698).
5. Preserve raw Sysmon evidence prior to any containment action approved by an analyst.

## Defensive Mitigations
- Enable PowerShell Script Block Logging (Event ID 4104) and Module Logging (Event ID 4103).
- Apply Constrained Language Mode and Windows Defender Application Control / AppLocker policies where supported.
- Restrict administrative PowerShell remoting using least-privilege accounts and Just-Enough-Administration (JEA).

## False-Positive Considerations
- Legitimate endpoint management agents, software deployment suites, and IT administration scripts occasionally use encoded commands or execution-policy bypass flags.
