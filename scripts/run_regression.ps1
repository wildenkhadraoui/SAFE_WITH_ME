# SAFE_WITH_ME — Repeatable Regression Test Runner (Windows PowerShell)
# Usage: .\scripts\run_regression.ps1
# Runs offline quality gates: Ruff, Pytest, Vitest, TypeScript, Vite build, Compose config, npm audit.

$ErrorActionPreference = "Continue"
$Failed = 0

function Run-Gate {
    param([string]$Name, [scriptblock]$Cmd)
    Write-Host "`n=== $Name ===" -ForegroundColor Cyan
    & $Cmd
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[FAIL] $Name (exit=$LASTEXITCODE)" -ForegroundColor Red
        $script:Failed++
    } else {
        Write-Host "[PASS] $Name" -ForegroundColor Green
    }
}

Run-Gate "Backend Ruff" { Push-Location backend; .\.venv\Scripts\ruff.exe check app tests; Pop-Location }
Run-Gate "Backend pip check" { backend\.venv\Scripts\python.exe -m pip check }
Run-Gate "Backend Pytest" { Push-Location backend; .\.venv\Scripts\python.exe -m pytest tests -v; Pop-Location }
Run-Gate "Frontend Vitest" { npm.cmd --prefix frontend test -- --run }
Run-Gate "Frontend TypeScript" { Push-Location frontend; npx.cmd tsc --noEmit; Pop-Location }
Run-Gate "Frontend Production Build" { npm.cmd --prefix frontend run build }
Run-Gate "Frontend npm audit" { npm.cmd --prefix frontend audit --omit=dev }
Run-Gate "Docker Compose Config" { docker compose config -q }

Write-Host "`n=== Regression Summary: $Failed failed gate(s) ==="
if ($Failed -gt 0) { exit 1 }
exit 0
