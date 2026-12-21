# SAFE_WITH_ME — Release Preflight Check (Windows PowerShell)
# Usage: .\scripts\preflight_check.ps1
# Validates required tooling, Compose config, Ollama, disk space, and secret hygiene.
# Never prints secret values. Returns non-zero exit code on blocking failures.

$ErrorActionPreference = "Continue"
$Failures = 0

function Check-Item {
    param([string]$Label, [bool]$Ok, [string]$Detail)
    if ($Ok) {
        Write-Host "[PASS] $Label — $Detail" -ForegroundColor Green
    } else {
        Write-Host "[FAIL] $Label — $Detail" -ForegroundColor Red
        $script:Failures++
    }
}

Write-Host "=== SAFE_WITH_ME Release Preflight Check ==="

# 1. Disk space (>= 10 GiB free recommended)
$FreeGB = [math]::Round((Get-PSDrive C).Free / 1GB, 2)
Check-Item "Disk Space (C:)" ($FreeGB -ge 10) "$FreeGB GiB free"

# 2. Backend venv & Python
$PyExe = "backend\.venv\Scripts\python.exe"
Check-Item "Backend Python venv" (Test-Path $PyExe) $PyExe

# 3. Node & npm.cmd
$NodeOk = $null -ne (Get-Command node -ErrorAction SilentlyContinue)
$NpmOk = $null -ne (Get-Command npm.cmd -ErrorAction SilentlyContinue)
Check-Item "Node.js / npm.cmd" ($NodeOk -and $NpmOk) "node=$NodeOk npm.cmd=$NpmOk"

# 4. Docker CLI & Daemon
$DockerCli = $null -ne (Get-Command docker -ErrorAction SilentlyContinue)
$DockerVer = if ($DockerCli) { docker info --format '{{.ServerVersion}}' 2>$null } else { $null }
Check-Item "Docker Engine" ($LASTEXITCODE -eq 0 -and [bool]$DockerVer) $(if ($DockerVer) { "Engine $DockerVer" } else { "Daemon offline (start Docker Desktop)" })

# 5. Docker Compose configuration validity
if ($DockerCli) {
    docker compose config -q 2>$null
    Check-Item "Docker Compose config" ($LASTEXITCODE -eq 0) "docker-compose.yml"
} else {
    Check-Item "Docker Compose config" $false "docker CLI missing"
}

# 6. Local Ollama & qwen2.5:1.5b availability
try {
    $Tags = Invoke-RestMethod -Uri "http://localhost:11434/api/tags" -TimeoutSec 5
    $HasQwen = [bool]($Tags.models | Where-Object { $_.name -like "qwen2.5:1.5b*" })
    Check-Item "Ollama qwen2.5:1.5b" $HasQwen "http://localhost:11434"
} catch {
    Check-Item "Ollama qwen2.5:1.5b" $false "Ollama unreachable at localhost:11434"
}

# 7. Git secret hygiene (ensure .env and backups are NOT tracked)
if (Test-Path ".git") {
    $TrackedBad = git ls-files .env backups/ *.pem *.key 2>$null
    Check-Item "Secret Hygiene (.git)" ([string]::IsNullOrWhiteSpace($TrackedBad)) "No tracked .env, backups, or keys"
} else {
    Write-Host "[WARN] Git repository not initialized." -ForegroundColor Yellow
}

# 8. Critical project files
foreach ($F in @("docker-compose.yml", ".env.example", "backend\Dockerfile", "frontend\Dockerfile", "scripts\backup_postgres.ps1", "scripts\backup_verify.py")) {
    Check-Item "File present: $F" (Test-Path $F) $F
}

Write-Host "=== Preflight Summary: $Failures failure(s) ==="
if ($Failures -gt 0) { exit 1 }
exit 0
