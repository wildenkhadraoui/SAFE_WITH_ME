# SAFE_WITH_ME — RAG Evaluation Report (Phase 5 Finalized)

**Evaluation Runner:** [run_rag_eval.py](../scripts/run_rag_eval.py)  
**Raw Measured Outputs:**
- Hybrid (`ChromaDB` + `all-MiniLM-L6-v2` ONNX CPU + BM25, `top_k=5`, real Ollama): [rag_eval_hybrid_results.json](./rag_eval_hybrid_results.json)
- Semantic vector-only (`ChromaDB` + `all-MiniLM-L6-v2` ONNX CPU, `top_k=5`): [rag_eval_semantic_results.json](./rag_eval_semantic_results.json)
- Keyword-only (`BM25`, `top_k=3`, real Ollama baseline): [rag_eval_results.json](./rag_eval_results.json)

**Corpus Evaluated:** 10 bundled defensive knowledge-base documents (`70` indexed chunks, `0` errors) — 5 playbooks/reference guides in `knowledge-base/`, 3 project docs in `docs/`, exported SAFE_WITH_ME detection rules, and verified MITRE ATT&CK mappings.  
**Vector Store:** Persistent **ChromaDB `1.5.9`** (cosine HNSW collection).  
**Embedding Model:** Cached **`all-MiniLM-L6-v2` ONNX** (`384`-dim, L2-normalized, `CPUExecutionProvider` — zero PyTorch, zero GPU VRAM used).  
**Generation Model:** Real local **Ollama `qwen2.5:1.5b`** (`Q4_K_M`, 1.5B, `http://localhost:11434`).

---

## 1. Real Three-Way Comparison (`keyword` vs `semantic` vs `hybrid`)

| Metric | Keyword-Only (`top_k=3`, LLM) | Semantic Vector-Only (`top_k=5`) | **Hybrid Vector+BM25 (`top_k=5`, LLM)** |
|---|---:|---:|---:|
| Mean Precision@K | `0.9524` | `0.9429` | **`0.9714`** |
| Hit Rate@K | `1.0000` (`7/7`) | `1.0000` (`7/7`) | **`1.0000`** (`7/7`) |
| MRR | `1.0000` | `1.0000` | **`1.0000`** |
| Mean Context Keyword Coverage | `0.8571` | `0.9286` | **`1.0000`** |
| Mean Citation Correctness | `1.0000` (`21/21`) | N/A *(retrieval only)* | **`1.0000`** (`35/35`) |
| Ollama Fallback Rate | `0.0%` (`0/7`) | N/A | **`0.0%`** (`0/7`) |

**Key Finding:** Hybrid ranking (`0.65 * cosine_similarity + 0.35 * normalized_BM25`) outperformed both individual retrievers, achieving **100% context keyword coverage** across all 7 defensive cybersecurity evaluation cases and **`0.9714` Mean Precision@5**.

---

## 2. Per-Case Hybrid Results (`top_k = 5`, Real ChromaDB + Real Ollama)

| Case ID | Category | Retrieval (ms) | P@5 | Top-1 Hybrid Score (Vec / KW) | Context KW | LLM Latency (ms) | Answer KW | Fallback |
|---|---|---:|---:|---:|---:|---:|---:|:---:|
| `ssh_bf` | SSH Brute Force | 405.10 *(cold ONNX)* | 1.00 | `0.7948` (`0.684` / `1.000`) | 1.00 | 11,024.43 | 0.25 | No |
| `powershell` | Suspicious PowerShell | 27.50 | 0.80 | `0.8708` (`0.801` / `1.000`) | 1.00 | 5,621.73 | 0.50 | No |
| `network_scan` | Network Scanning | 25.56 | 1.00 | `0.7722` (`0.650` / `1.000`) | 1.00 | 5,653.19 | 1.00 | No |
| `suspicious_c2` | Suspicious Network / C2 | 29.10 | 1.00 | `0.7200` (`0.569` / `1.000`) | 1.00 | 6,200.99 | 0.25 | No |
| `mitre_sudo` | MITRE ATT&CK / Sudo | 32.75 | 1.00 | `0.7238` (`0.575` / `1.000`) | 1.00 | 4,412.82 | 1.00 | No |
| `incident_ir` | Incident Investigation | 30.18 | 1.00 | `0.7671` (`0.642` / `1.000`) | 1.00 | 5,334.77 | 1.00 | No |
| `risk_score` | Risk Score Interpretation | 30.25 | 1.00 | `0.8873` (`0.827` / `1.000`) | 1.00 | 6,161.20 | 1.00 | No |

- **Mean warm retrieval latency (after first ONNX load):** **`29.2 ms`** (`25.6–32.8 ms` for 70 vectors + BM25).
- **Mean Ollama generation latency (`qwen2.5:1.5b`):** **`6,344 ms`** (`4.4s–11.0s`).

---

## 3. Observations & Error Analysis

1. **All 7 cases resolved both `risk_score` and `incident_ir` gaps** seen in `keyword k=3`: moving to hybrid `top_k=5` pushed `risk_score` answer keyword coverage from `0.00` → **`1.00`** and `incident_ir` from `0.75` → **`1.00`**.
2. **Real semantic discrimination confirmed:** Standalone embedding test showed cosine similarity `0.5597` between `"SSH brute force attack"` and `"Repeated sshd failed password login"` vs `0.0453` against `"PowerShell encoded command execution"`.
3. **Minor noise on `powershell` (`P@5 = 0.80`):** 4 of 5 chunks were from expected playbooks/rules/MITRE docs; 1 chunk came from `PHASE2_EVENT_COLLECTION.md` (mentions Sysmon/PowerShell parsers). Optional `source_type` filtering isolates pure playbooks when desired.
4. **Compact 1.5B generation paraphrasing:** On `ssh_bf` and `suspicious_c2`, the model retrieved 100% of expected context keywords (`Context KW = 1.00`) and returned 100% valid citations, but paraphrased specific literal tokens (`authorized_keys`, `false positive`), keeping strict literal `Answer KW = 0.25`. This provides a clear measurable baseline for future Phase 6–8 fine-tuning experiments.

---

## 4. Reproducing These Results

```powershell
# Hybrid vector + BM25 + real Ollama generation
backend\.venv\Scripts\python.exe scripts/run_rag_eval.py --mode hybrid --top-k 5 --with-llm --output docs/rag_eval_hybrid_results.json

# Semantic vector-only retrieval
backend\.venv\Scripts\python.exe scripts/run_rag_eval.py --mode semantic --top-k 5 --output docs/rag_eval_semantic_results.json
```
