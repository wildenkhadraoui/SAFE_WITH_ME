# SAFE_WITH_ME — Operations, Backup & Recovery Runbook

## 1. PostgreSQL Backup & Restore

Scripts located in `scripts/`:

```powershell
# Create timestamped SQL dump + SHA-256 checksum
.\scripts\backup_postgres.ps1

# Verify checksum and restore (ONLY after confirming target DB!)
.\scripts\restore_postgres.ps1 -BackupFile backups\safe_with_me_YYYYMMDD_HHMMSS.sql
```

**Safety rule:** Never overwrite a populated database without explicit operator confirmation and a fresh pre-restore backup.

## 2. Persistent Volumes

| Volume | Mounted Path | Purpose |
|---|---|---|
| `postgres_data` | `/var/lib/postgresql/data` | All 19 relational tables (users, sessions, events, alerts, datasets, RAG metadata, audit logs) |
| `chroma_data` | `/app/chroma_db` | Persistent ChromaDB HNSW vector index |
| `dataset_data` | `/app/data/datasets` | Downloaded/imported raw benchmark files |
| `uploads_data` | `/app/uploads/knowledge_base` | Uploaded knowledge base documents |

## 3. Health & Recovery Procedures

- **Liveness:** `GET /api/v1/health` (fast, zero external dependency).
- **Readiness:** `GET /api/v1/health/ready` (`200` when DB reachable, `503` degraded otherwise).
- **Aggregated status:** `GET /api/v1/system/status` (returns `null`/unavailable cleanly when DB offline — never fabricates metrics).
- **Ollama down:** AI endpoints gracefully return an evidence-only fallback with `fallback_used: true` — core SIEM/detection remains fully functional.
- **ChromaDB desync:** Re-index with `POST /api/v1/rag/documents/seed` (idempotent).
- **Migration rollback:** Take a backup, then `alembic downgrade -1` inside `backend/`.

## 4. Current Verification Status

Docker Desktop daemon remained unavailable during Phase 9 (`npipe:////./pipe/dockerDesktopLinuxEngine` not found). Live PostgreSQL migration apply (`0006`–`0007`), restart recovery, and live `backup_postgres.ps1` / `restore_postgres.ps1` execution remain **pending** Docker Desktop startup.
