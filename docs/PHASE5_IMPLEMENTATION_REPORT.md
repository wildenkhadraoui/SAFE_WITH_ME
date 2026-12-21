# SAFE_WITH_ME — Phase 5 Finalization & Verification Report

**Phase:** Phase 5 — RAG & Knowledge Intelligence (Finalized)  
**Date:** 2026-12-20  
**Official Name:** `SAFE_WITH_ME`  
**Phase 6 Status:** Not started (held as instructed until Phase 5 sign-off).

---

## 1. Root Causes Diagnosed & Fixed

1. **ChromaDB Installation (`chromadb 1.5.9`):**
   - Earlier download dropped on `numpy-2.4.6` over a slow/flaky DNS link.
   - Reinstalled cleanly with `--prefer-binary --timeout 60 --retries 10 --resume-retries 10`.
   - `pip check` confirms: **`No broken requirements found.`**
2. **`tokenizers 1.0.0` Incompatibility with ChromaDB's Built-in `ONNXMiniLM_L6_V2`:**
   - `chromadb 1.5.9` declares `tokenizers>=0.13.2` with no upper bound, so pip resolved `tokenizers 1.0.0`, which removed `Tokenizer.enable_truncation()` and `Tokenizer.encode()` in favor of `Truncation`/`Padding` + `tokenizer.compile()`.
   - **Fix:** Updated [embeddings.py](../backend/app/rag/embeddings.py) (`_DirectONNXMiniLM`) to run the cached, SHA-256–verified `all-MiniLM-L6-v2` ONNX model (`90.4 MB`, `384`-dim) directly via `onnxruntime` on **`CPUExecutionProvider`** with dual support for **both `tokenizers >= 1.0` (`compile()` API) and legacy `tokenizers < 1.0`**. Preserves 100% of the RTX 3050's 6 GB GPU VRAM for Ollama.
3. **Upload Memory-Exhaustion Protection & Deprecation Cleanup:**
   - Updated [api/rag.py](../backend/app/api/rag.py) to use bounded reads (`max_bytes + 1` → HTTP `413 Content Too Large`) before validation.
   - Replaced deprecated `HTTP_422_UNPROCESSABLE_ENTITY` with `HTTP_422_UNPROCESSABLE_CONTENT` in `api/rag.py` and `api/intelligence.py`.
   - Fixed test isolation in `tests/test_ai.py` (`rag_enabled=False` for mocked unit tests so they never trigger network model downloads).
   - Updated [scripts/run_rag_eval.py](../scripts/run_rag_eval.py) to isolate eval runs in a temporary ChromaDB directory so `./chroma_db` is never polluted with ephemeral SQLite UUIDs.

---

## 2. ChromaDB Persistence & Embedding Verification

- **Installed packages:** `chromadb 1.5.9`, `onnxruntime 1.32.0`, `tokenizers 1.0.0`, `numpy 2.4.6`, `pypdf 6.21.4`, `python-docx 1.2.0`, `python-multipart 0.0.37`.
- **On-disk persistence test (both standalone script and Pytest `test_chromadb_persistent_storage_and_restart`):**
  - Upserted 2 vectors → `count = 2`
  - Destroyed client & reopened same directory (simulating restart) → `count = 2`
  - Cosine query similarity → `('doc1:0', 0.9986)` vs `('doc2:0', 0.0526)`
  - Metadata filter (`document_id='doc2'`) → `['doc2:0']`
  - Delete by document ID → `count = 1`
- **Real 384-dim ONNX CPU semantic similarity check:**
  - `DIM = (3, 384)`
  - `SIM('SSH brute force attack', 'Repeated sshd failed password login') = 0.5597`
  - `SIM('SSH brute force attack', 'PowerShell encoded command execution') = 0.0453`
- **Graceful fallback check:** Verified `RAGRetriever` degrades cleanly to `retrieval_mode: "keyword_fallback"` if embeddings raise a runtime error.

---

## 3. Actual Hybrid Evaluation Metrics (`top_k = 5`, Real ChromaDB + Real Ollama)

Executed:
```powershell
backend\.venv\Scripts\python.exe scripts/run_rag_eval.py --mode hybrid --top-k 5 --with-llm --output docs/rag_eval_hybrid_results.json
```

| Metric | Keyword (`k=3`) | Semantic (`k=5`) | **Hybrid (`k=5`)** |
|---|---:|---:|---:|
| Chunks Indexed | 70 | 70 | **70** (`10` docs, `0` errors) |
| Mean Precision@K | `0.9524` | `0.9429` | **`0.9714`** |
| Hit Rate@K | `1.0000` | `1.0000` | **`1.0000`** |
| MRR | `1.0000` | `1.0000` | **`1.0000`** |
| Mean Context KW Coverage | `0.8571` | `0.9286` | **`1.0000`** |
| Mean Citation Correctness | `1.0000` | N/A | **`1.0000`** (`35/35`) |
| Ollama Fallback Rate | `0.0%` | N/A | **`0.0%`** (`0/7`, avg `6.34s`) |

Full per-case data: [RAG_EVALUATION.md](./RAG_EVALUATION.md) and [rag_eval_hybrid_results.json](./rag_eval_hybrid_results.json).

---

## 4. Complete Application Test Results

| Check | Result |
|---|---|
| `pip check` (`backend\.venv`) | **Passed** — `No broken requirements found.` |
| `pytest tests -v` (all Phases 1–5 + real ChromaDB persistence) | **Passed** — **`28 passed in 8.94s`** (0 warnings, 0 failures) |
| `ruff check app tests scripts/*.py` | **Passed** — `All checks passed!` |
| `npm.cmd --prefix frontend run build` (`tsc && vite build`) | **Passed** (`dist/assets/index-DEhE8nea.js`, `654.08 kB`) |
| `npm.cmd --prefix frontend test` (`vitest v4.1.12`) | **Passed** — **`1 passed (1), Tests: 6 passed (6)`** |
| Real Ollama (`qwen2.5:1.5b`, `localhost:11434`) | **Passed** — `0/7` fallbacks, `35/35` valid citations |
| Security scan (`subprocess`/`os.system`/`eval`/`exec`/`pickle`/`yaml.load`) | **Passed** — `0` matches in `backend/app/` |
| Security scan (credential logging/exposure) | **Passed** — only boolean `.configured` checks & outbound Wazuh Bearer header |

---

## 5. Security Review Summary

- **File uploads:** Extension allowlist (`.pdf`, `.txt`, `.md`, `.markdown`, `.docx`, `.json`, `.csv`), path-traversal filename sanitization, bounded streaming read (`HTTP 413` on oversize), empty-file rejection.
- **Prompt-injection protection:** Telemetry inside `<untrusted_evidence>`, RAG excerpts inside `<untrusted_knowledge>`, closing-tag neutralization, and explicit `SECURITY NOTICE` warnings surfaced in response JSON.
- **Local-only inference:** Ollama bound to `http://localhost:11434`, ONNX embeddings strictly local on CPU (`CPUExecutionProvider`).
- **Audit logging:** Every ingest, delete, detection, correlation, AI, and RAG request writes to `audit_logs`.
- **No autonomous response actions:** `ENABLE_AUTONOMOUS_RESPONSE=false`, `RESPONSE_SIMULATION_MODE=true`, `human_review_required=true`.
- **Known security gap:** Full multi-user authentication and RBAC are not yet implemented (only optional `AI_OPTIONAL_API_KEY` header guard exists). Keep SAFE_WITH_ME bound to `127.0.0.1` / localhost.

---

## 6. Remaining Environmental Limitation

- **Docker Desktop PostgreSQL (`safe_with_me_db`):** Earlier in this session PostgreSQL was verified live at migration **`0005_phase5_rag (head)` with all 14 tables**. During a subsequent server restart, Docker Desktop exited (`0x40010004` in host logs). Because GUI tray daemons cannot persist from non-interactive tool sessions on Windows, please launch **Docker Desktop** from the Start menu and run:
  ```powershell
  docker compose up -d db
  Set-Location backend
  .\.venv\Scripts\alembic.exe current
  ```
  Existing PostgreSQL volume data (`safewithme_postgres_data`) is intact and preserved.
- **Non-blocking frontend warning:** Vite bundle exceeds 500 kB due to Recharts (scheduled for `React.lazy()` code-splitting in Phase 10).
