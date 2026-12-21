# SAFE_WITH_ME — Safe Restore Script (Windows PowerShell)
# Usage:
#   .\scripts\restore_postgres.ps1 -BackupDir backups\safe_with_me_backup_YYYYMMDD_HHMMSS -ConfirmRestore
#
# Safety guarantees:
#   1. Verifies manifest.json and every SHA-256 checksum BEFORE restoring anything.
#   2. Refuses destructive database restore unless -ConfirmRestore is explicitly supplied.
#   3. Copies UTF-8 SQL dump into container and runs psql -v ON_ERROR_STOP=1 -f (safe encoding).

param(
    [Parameter(Mandatory = $true)]
    [string]$BackupDir,
    [string]$ContainerName = "safe_with_me_db",
    [string]$DbUser = "safe_with_me_user",
    [string]$DbName = "safe_with_me",
    [string]$ChromaDir = "backend\chroma_db",
    [string]$UploadsDir = "backend\uploads",
    [string]$DatasetsDir = "data\datasets",
    [switch]$RestoreFiles,
    [switch]$ConfirmRestore
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path $BackupDir)) {
    throw "Backup directory not found: $BackupDir"
}

$PythonExe = "backend\.venv\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) {
    $PythonExe = "python"
}

Write-Host "Verifying backup integrity (manifest.json + SHA-256)..."
& $PythonExe scripts\backup_verify.py verify $BackupDir
if ($LASTEXITCODE -ne 0) {
    throw "Backup integrity verification FAILED. Aborting restore."
}

if (-not $ConfirmRestore) {
    Write-Host "Dry-run check complete. Re-run with -ConfirmRestore to apply destructive restore."
    exit 0
}

$SqlFile = Join-Path $BackupDir "postgres\${DbName}.sql"
if (Test-Path $SqlFile) {
    $RemoteDump = "/tmp/safe_with_me_restore.sql"
    Write-Host "Copying SQL dump into container '$ContainerName'..."
    docker cp $SqlFile "${ContainerName}:${RemoteDump}"
    if ($LASTEXITCODE -ne 0) {
        throw "docker cp failed with exit code $LASTEXITCODE"
    }
    Write-Host "Restoring PostgreSQL database '$DbName'..."
    docker exec $ContainerName psql -v ON_ERROR_STOP=1 -U $DbUser -d $DbName -f $RemoteDump
    $PsqlExit = $LASTEXITCODE
    docker exec $ContainerName rm -f $RemoteDump | Out-Null
    if ($PsqlExit -ne 0) {
        throw "psql restore failed with exit code $PsqlExit"
    }
    Write-Host "PostgreSQL restore complete."
} else {
    Write-Host "No postgres SQL dump in '$BackupDir'; skipping database restore."
}

if ($RestoreFiles) {
    foreach ($Pair in @(
        @{ Label = "chroma_db"; Dest = $ChromaDir },
        @{ Label = "uploads"; Dest = $UploadsDir },
        @{ Label = "datasets"; Dest = $DatasetsDir }
    )) {
        $Src = Join-Path $BackupDir $Pair.Label
        if (Test-Path $Src) {
            Write-Host "Restoring $($Pair.Label) -> '$($Pair.Dest)'..."
            if (Test-Path $Pair.Dest) {
                $Bak = "$($Pair.Dest).pre_restore_$(Get-Date -Format 'yyyyMMdd_HHmmss')"
                Move-Item -Path $Pair.Dest -Destination $Bak
                Write-Host "Preserved previous directory at '$Bak'."
            }
            Copy-Item -Path $Src -Destination $Pair.Dest -Recurse -Force
        }
    }
}

Write-Host "Restore procedure finished. Run health check and verify Alembic revision + row counts."
