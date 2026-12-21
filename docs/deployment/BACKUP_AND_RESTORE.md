# SAFE_WITH_ME — Backup & Restore Guide

Historical backup/DR drill evidence is recorded in [FINAL_OPERATIONAL_VERIFICATION_REPORT.md](../../FINAL_OPERATIONAL_VERIFICATION_REPORT.md) and [BACKUP_AND_DISASTER_RECOVERY.md](../BACKUP_AND_DISASTER_RECOVERY.md).

## Create & Verify a Timestamped Backup

```powershell
# 1. Create backup (PostgreSQL SQL dump + persistent data dirs + SHA-256 manifest)
powershell.exe -ExecutionPolicy Bypass -File scripts\backup_postgres.ps1

# 2. Verify SHA-256 manifest integrity
backend\.venv\Scripts\python.exe scripts\backup_verify.py verify backups\safe_with_me_backup_<TIMESTAMP>
```

Verified existing backups (both `18/18` files passed SHA-256 in Phase 15):
- `backups\safe_with_me_backup_20261221_012226`
- `backups\safe_with_me_backup_20261221_091348`

## Restore Drill (Isolated — Safe)

Use [restore_postgres.ps1](../../scripts/restore_postgres.ps1) against an isolated test database first before overwriting any operational database. Always verify `manifest.json` before restoring.
