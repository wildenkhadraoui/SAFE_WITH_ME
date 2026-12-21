# SAFE_WITH_ME — Full Backup Script (Windows PowerShell)
# Usage:
#   .\scripts\backup_postgres.ps1
#   .\scripts\backup_postgres.ps1 -SkipDatabase   # Back up ChromaDB, uploads, and datasets offline
#
# Creates a timestamped backup directory under backups\safe_with_me_backup_<timestamp> containing:
#   - postgres\safe_with_me.sql (UTF-8 via pg_dump -f + docker cp; avoids PS 5.1 UTF-16 corruption)
#   - chroma_db\                (persistent vector store, if present)
#   - uploads\                  (uploaded knowledge-base documents, if present)
#   - datasets\                 (local dataset storage, if present)
#   - manifest.json             (SHA-256 checksums for every file)
# Never overwrites an existing backup directory and cleans up incomplete backups on failure.

param(
    [string]$ContainerName = "safe_with_me_db",
    [string]$DbUser = "safe_with_me_user",
    [string]$DbName = "safe_with_me",
    [string]$BackupRoot = "backups",
    [string]$ChromaDir = "backend\chroma_db",
    [string]$UploadsDir = "backend\uploads",
    [string]$DatasetsDir = "data\datasets",
    [switch]$SkipDatabase
)

$ErrorActionPreference = "Stop"
$Stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$BackupDir = Join-Path $BackupRoot "safe_with_me_backup_$Stamp"

if (Test-Path $BackupDir) {
    throw "Refusing to overwrite existing backup directory: $BackupDir"
}

if (-not (Test-Path $BackupRoot)) {
    New-Item -ItemType Directory -Path $BackupRoot | Out-Null
}
New-Item -ItemType Directory -Path $BackupDir | Out-Null

$PythonExe = "backend\.venv\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) {
    $PythonExe = "python"
}

try {
    if (-not $SkipDatabase) {
        $PgDir = Join-Path $BackupDir "postgres"
        New-Item -ItemType Directory -Path $PgDir | Out-Null
        $RemoteDump = "/tmp/safe_with_me_dump_$Stamp.sql"
        $LocalDump = Join-Path $PgDir "${DbName}.sql"

        Write-Host "Dumping PostgreSQL database '$DbName' from container '$ContainerName'..."
        docker exec $ContainerName pg_dump -U $DbUser -d $DbName --clean --if-exists --encoding=UTF8 -f $RemoteDump
        if ($LASTEXITCODE -ne 0) {
            throw "pg_dump failed with exit code $LASTEXITCODE"
        }
        docker cp "${ContainerName}:${RemoteDump}" $LocalDump
        if ($LASTEXITCODE -ne 0) {
            throw "docker cp failed with exit code $LASTEXITCODE"
        }
        docker exec $ContainerName rm -f $RemoteDump | Out-Null
    } else {
        Write-Host "Skipping PostgreSQL dump (-SkipDatabase specified)."
    }

    foreach ($Pair in @(
        @{ Label = "chroma_db"; Path = $ChromaDir },
        @{ Label = "uploads"; Path = $UploadsDir },
        @{ Label = "datasets"; Path = $DatasetsDir }
    )) {
        if (Test-Path $Pair.Path) {
            Write-Host "Copying $($Pair.Label) from '$($Pair.Path)'..."
            Copy-Item -Path $Pair.Path -Destination (Join-Path $BackupDir $Pair.Label) -Recurse -Force
        } else {
            Write-Host "Skipping $($Pair.Label) (directory not found: $($Pair.Path))."
        }
    }

    Write-Host "Generating SHA-256 manifest.json..."
    & $PythonExe scripts\backup_verify.py build $BackupDir --alembic-head "0008_phase10_incidents_response"
    if ($LASTEXITCODE -ne 0) {
        throw "Manifest generation failed with exit code $LASTEXITCODE"
    }

    Write-Host "Backup complete and verified: $BackupDir"
} catch {
    Write-Warning "Backup failed; removing incomplete directory '$BackupDir'."
    if (Test-Path $BackupDir) {
        Remove-Item -Path $BackupDir -Recurse -Force
    }
    throw
}
