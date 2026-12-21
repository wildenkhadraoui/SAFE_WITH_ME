# SAFE_WITH_ME — Installation Guide (Windows PowerShell)

## Prerequisites

- **OS:** Windows 11 (or Linux/macOS with equivalent shell commands)
- **Docker Desktop** (for the 3-container release stack)
- **Python 3.11+** (local backend development & tests)
- **Node.js 22+** (`npm.cmd` on Windows PowerShell)
- **Ollama** (optional for core SIEM/detection; required for local AI analysis) with `qwen2.5:1.5b`
- **Disk:** ≥10 GiB free; **RAM:** ≥16 GiB recommended (32 GiB tested)

## 1. Configure Environment

```powershell
Copy-Item .env.example .env
# Edit .env with strong SECRET_KEY (>=32 chars) and POSTGRES_PASSWORD for non-dev use.
```

## 2. Run Preflight Check

```powershell
powershell.exe -ExecutionPolicy Bypass -File scripts\preflight_check.ps1
```

## 3. Start Stack (Docker Compose — Recommended)

```powershell
powershell.exe -ExecutionPolicy Bypass -File scripts\start_stack.ps1 -Build
powershell.exe -ExecutionPolicy Bypass -File scripts\verify_stack_health.ps1
```

Access:
- UI: `http://127.0.0.1:3000`
- API: `http://127.0.0.1:8000`
- OpenAPI docs *(disabled in production)*: `http://127.0.0.1:8000/docs`

## 4. Local Development Without Docker (Optional)

```powershell
# Backend
python -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt -r backend\requirements-dev.txt
backend\.venv\Scripts\uvicorn.exe app.main:app --app-dir backend --reload --port 8000

# Frontend
cd frontend
npm.cmd install
npm.cmd run dev
```
