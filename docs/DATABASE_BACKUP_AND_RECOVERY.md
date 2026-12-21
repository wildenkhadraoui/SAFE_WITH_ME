# SAFE_WITH_ME — Database Backup, Recovery & Migration Strategy

## 1. Automated Backup & Restore Scripts

Two Windows PowerShell scripts are provided in `scripts/`:

### Backup (`scripts/backup_postgres.ps1`)
Creates a timestamped logical dump using `pg_dump --clean --if-exists` and generates a `.sha256` integrity checksum file:
```powershell
.\scripts\backup_postgres.ps1
```
Output: `backups\safe_with_me_YYYYMMDD_HHMMSS.sql` + `.sha256`.

### Restore (`scripts/restore_postgres.ps1`)
Verifies the SHA-256 checksum (if present) before piping the dump back into PostgreSQL:
```powershell
.\scripts\restore_postgres.ps1 -BackupFile backups\safe_with_me_YYYYMMDD_HHMMSS.sql
```

*(Never commit `backups/` to Git; store encrypted off-host copies for production deployments.)*

## 2. Alembic Migration Chain & Rollback

| Revision | Scope | Tables Added |
|---|---|---|
| `0001_phase1_foundation` | Foundation | `integrations`, `audit_logs` |
| `0002_phase2_telemetry` | Telemetry | `agents`, `security_events` |
| `0003_phase3_detection_ti` | Detection & TI | `mitre_techniques`, `detection_rules`, `alerts`, `correlated_incidents`, `threat_indicators` |
| `0004_phase4_ai_conversations` | Local AI | `ai_conversations`, `ai_messages` |
| `0005_phase5_rag` | RAG | `knowledge_documents`, `knowledge_chunks` |
| `0006_phase6_datasets` | Datasets | `dataset_registry`, `dataset_records`, `dataset_evaluations` |
| `0007_phase8_auth_rbac` | Auth & RBAC | `users`, `user_sessions` |

**Total schema tables at head (`0007_phase8_auth_rbac`): `19`.**

### Applying Pending Migrations (once Docker Desktop is started)
```powershell
docker compose up -d db
Push-Location backend
.\.venv\Scripts\alembic.exe current
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\alembic.exe current
Pop-Location
```

### Safe Rollback Procedure
Always take a backup **before** downgrading:
```powershell
.\scripts\backup_postgres.ps1
Push-Location backend
.\.venv\Scripts\alembic.exe downgrade -1
Pop-Location
```

### ChromaDB Vector Store Backup
Alongside PostgreSQL, back up `./chroma_db/` consistently (it stores HNSW vectors linked by `chunk_id` to `knowledge_chunks`). If out of sync, re-run `POST /api/v1/rag/documents/seed` or re-upload missing documents.

## 3. Current Operational Status (Honest Verification)

During Phase 8 verification, Docker Desktop remained offline (`npipe:////./pipe/dockerDesktopLinuxEngine` not found). Therefore:
- Offline PostgreSQL DDL generation for `0001 → 0007` was **verified** via `alembic upgrade head --sql`.
- Live PostgreSQL execution of `0006`/`0007` and live `backup_postgres.ps1` / `restore_postgres.ps1` drill remain **pending** until Docker Desktop is started manually.
