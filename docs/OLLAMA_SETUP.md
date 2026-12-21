# SAFE_WITH_ME — Ollama Setup & Troubleshooting Guide

## 1. Verified Local Environment

During Phase 4 verification, Ollama was reachable at `http://localhost:11434` with the following model installed:

- **Model:** `qwen2.5:1.5b`
- **Format / Quantization:** GGUF `Q4_K_M` (~986 MB)
- **Parameter Size:** `1.5B`
- **Context Length:** `32768`

Do **not** re-download `qwen2.5:1.5b` if it already appears in `GET http://localhost:11434/api/tags`.

## 2. Configuration (`.env`)

```env
AI_ENABLED=true
OLLAMA_BASE_URL=http://localhost:11434
BASE_MODEL_NAME=qwen2.5:1.5b
OLLAMA_TIMEOUT_SECONDS=90.0
OLLAMA_MAX_TOKENS=768
OLLAMA_TEMPERATURE=0.2
OLLAMA_NUM_CTX=4096
# Optional: protect AI endpoints with a shared header key
AI_OPTIONAL_API_KEY=
```

## 3. Verifying Connectivity (PowerShell)

```powershell
Invoke-RestMethod -Uri 'http://localhost:11434/api/tags' | ConvertTo-Json -Depth 3
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/v1/ai/health' | ConvertTo-Json -Depth 3
```

## 4. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `status: "unavailable"` | Ollama desktop app/service is not running | Start Ollama on Windows and verify port `11434` responds |
| `status: "model_missing"` | `BASE_MODEL_NAME` does not match installed tag | Set `BASE_MODEL_NAME=qwen2.5:1.5b` (exact tag shown in `/api/tags`) |
| `status: "timeout"` | First cold load of model took longer than timeout | Increase `OLLAMA_TIMEOUT_SECONDS` (e.g., `120.0`) or warm up model via `ollama run qwen2.5:1.5b` |
| `ollama` not recognized in terminal | Binary not added to shell PATH | SAFE_WITH_ME communicates over HTTP (`localhost:11434`), so PATH is optional; restart terminal if needed |
