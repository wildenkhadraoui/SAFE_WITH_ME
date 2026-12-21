# SAFE_WITH_ME — Safe Stack Startup (Windows PowerShell)
# Usage: .\scripts\start_stack.ps1
# Starts PostgreSQL, FastAPI backend, and React/Nginx frontend without recreating volumes.

param(
    [switch]$Build,
    [int]$TimeoutSeconds = 120
)

$ErrorActionPreference = "Stop"

docker info --format '{{.ServerVersion}}' 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Error "Docker Desktop engine is not running. Start Docker Desktop and wait until it is healthy."
    exit 2
}

docker compose config -q
if ($LASTEXITCODE -ne 0) {
    Write-Error "docker-compose.yml validation failed."
    exit 3
}

if ($Build) {
    Write-Host "Building and starting SAFE_WITH_ME containers (preserving all persistent volumes)..."
    docker compose up -d --build
} else {
    Write-Host "Starting SAFE_WITH_ME containers (preserving all persistent volumes)..."
    docker compose up -d
}
if ($LASTEXITCODE -ne 0) {
    Write-Error "docker compose up failed."
    exit 4
}

$Deadline = (Get-Date).AddSeconds($TimeoutSeconds)
while ((Get-Date) -lt $Deadline) {
    $States = docker ps --filter "name=safe_with_me" --format '{{.Names}}:{{.Status}}'
    $HealthyCount = ($States | Where-Object { $_ -match '\(healthy\)' }).Count
    if ($HealthyCount -ge 3) {
        Write-Host "All 3 SAFE_WITH_ME containers are healthy." -ForegroundColor Green
        docker ps --filter "name=safe_with_me" --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
        exit 0
    }
    Start-Sleep -Seconds 3
}

Write-Warning "Timed out waiting for all 3 containers to become healthy."
docker ps --filter "name=safe_with_me" --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
exit 5
