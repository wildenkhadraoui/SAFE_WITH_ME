# SAFE_WITH_ME — Live Stack Health Verification (Windows PowerShell)
# Usage: .\scripts\verify_stack_health.ps1
# Verifies backend liveness, DB readiness, 8/8 dependency health, and frontend HTTP/security headers.

param(
    [string]$BackendUrl = "http://127.0.0.1:8000/api/v1",
    [string]$FrontendUrl = "http://127.0.0.1:3000/"
)

$ErrorActionPreference = "Continue"
$Failed = 0

try {
    $Liveness = Invoke-RestMethod -Uri "$BackendUrl/health" -TimeoutSec 10
    Write-Host "[PASS] Backend liveness: $($Liveness.status) ($($Liveness.phase))" -ForegroundColor Green
} catch {
    Write-Host "[FAIL] Backend liveness unreachable: $($_.Exception.Message)" -ForegroundColor Red
    $Failed++
}

try {
    $Ready = Invoke-RestMethod -Uri "$BackendUrl/health/ready" -TimeoutSec 10
    Write-Host "[PASS] Backend readiness: $($Ready.status) (db=$($Ready.database_connected))" -ForegroundColor Green
} catch {
    Write-Host "[FAIL] Backend readiness failed: $($_.Exception.Message)" -ForegroundColor Red
    $Failed++
}

try {
    $Deps = Invoke-RestMethod -Uri "$BackendUrl/health/dependencies" -TimeoutSec 30
    $Color = if ($Deps.overall_status -eq "healthy") { "Green" } else { "Yellow" }
    Write-Host "[INFO] Dependencies overall: $($Deps.overall_status) (cached=$($Deps.cached))" -ForegroundColor $Color
    $Deps.dependencies.PSObject.Properties | ForEach-Object {
        $Tag = if ($_.Value.status -eq "healthy") { "PASS" } else { "WARN" }
        Write-Host "  [$Tag] $($_.Name): $($_.Value.status)"
        if ($_.Value.status -eq "unavailable") { $script:Failed++ }
    }
} catch {
    Write-Host "[FAIL] Dependencies check failed: $($_.Exception.Message)" -ForegroundColor Red
    $Failed++
}

try {
    $Fe = Invoke-WebRequest -Uri $FrontendUrl -UseBasicParsing -TimeoutSec 10
    $OkFe = ($Fe.StatusCode -eq 200) -and ($Fe.Headers["X-Frame-Options"] -eq "DENY")
    if ($OkFe) {
        Write-Host "[PASS] Frontend HTTP 200 + X-Frame-Options: DENY (Server: $($Fe.Headers['Server']))" -ForegroundColor Green
    } else {
        Write-Host "[WARN] Frontend status=$($Fe.StatusCode) X-Frame-Options=$($Fe.Headers['X-Frame-Options'])" -ForegroundColor Yellow
        $Failed++
    }
} catch {
    Write-Host "[FAIL] Frontend unreachable: $($_.Exception.Message)" -ForegroundColor Red
    $Failed++
}

if ($Failed -gt 0) { exit 1 }
exit 0
