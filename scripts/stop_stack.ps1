# SAFE_WITH_ME — Safe Stack Shutdown (Windows PowerShell)
# Usage: .\scripts\stop_stack.ps1
# Stops containers cleanly while ALWAYS preserving persistent PostgreSQL, ChromaDB, dataset, upload, and ONNX volumes.

$ErrorActionPreference = "Stop"

docker info --format '{{.ServerVersion}}' 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Docker Desktop is already stopped; no containers to stop."
    exit 0
}

Write-Host "Stopping SAFE_WITH_ME containers (all persistent volumes preserved)..."
docker compose stop
if ($LASTEXITCODE -ne 0) {
    Write-Error "docker compose stop failed with exit code $LASTEXITCODE"
    exit 1
}
Write-Host "SAFE_WITH_ME containers stopped cleanly. Data volumes were NOT removed." -ForegroundColor Green
exit 0
