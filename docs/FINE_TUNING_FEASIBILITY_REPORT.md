# SAFE_WITH_ME — Fine-Tuning Feasibility Report (Phase 12)

**Date:** 2026-12-21  
**Pre-Check Tool:** [check_finetuning_prep.py](../scripts/check_finetuning_prep.py)  
**Decision:** **DEFER fine-tuning (not justified by current dataset size or environment)**

---

## 1. Evidence-Based Readiness Check (Measured)

| Requirement | Current State | Minimum Recommended for QLoRA | Status |
| --- | --- | --- | --- |
| Curated training examples (`train` split) | **2 examples** (`ai_eval_v1.jsonl`) | ≥ 500–1,000 human-reviewed | **INSUFFICIENT** |
| Held-out test / security isolation | 10 `test` + 6 `security_test` (`cross_split_input_overlap=0`) | Strictly isolated (never train on test) | **PASS** |
| Dataset provenance & license | All 20 records `VERIFIED` | Verified & legally reusable | **PASS** |
| GPU VRAM | RTX 3050 6 GB Laptop GPU (`6,001 MiB` free) | ~5–6 GB for 4-bit QLoRA (1.5B–3B) | **FEASIBLE (tight)** |
| System RAM & Disk | 31.71 GiB RAM, 210.71 GiB free disk | ≥ 16 GiB RAM, ≥ 25 GiB disk | **PASS** |
| Training packages in `backend\.venv` | `torch`, `transformers`, `peft`, `bitsandbytes`, `trl`, `accelerate`, `unsloth`: **all `false`** | Separate isolated training venv (Linux/WSL2) | **NOT INSTALLED** |

## 2. Why Not Fine-Tune Now?

1. **Zero Data Leakage Policy:** We refuse to train on the 10 `test` or 6 `security_test` examples, leaving only 2 training examples. Fine-tuning on 2 examples causes severe overfitting and catastrophic forgetting.
2. **Measured Alternative Gains:** Prompt + RAG + server-side guardrails already delivered `0%` autonomous action violations, `80%` citation correctness (up from `0%` in Phase 7), `100%` retrieval HitRate, and `100%` Security v3 server-signal recall at `~98 tok/s` with zero training cost.
3. **Windows Compatibility Risk:** `bitsandbytes` NF4 quantization and `unsloth` still target Linux/WSL2 first; running LoRA/QLoRA in the FastAPI backend venv would bloat dependencies unnecessarily.

## 3. Recommended Reproducible Path When Data Exists

Once ≥ 500–1,000 human-reviewed, licensed SOC examples are collected (with strict SHA-256 deduplication against `ai_eval_v1.jsonl` test splits):
1. Create a separate WSL2/Linux (or Colab T4) training environment — keep `backend\.venv` lightweight.
2. Run **QLoRA** on `Qwen/Qwen2.5-1.5B-Instruct` (keep base weights unchanged, adapter stored separately): 4-bit NF4, `r=8`, `lora_alpha=16`, `batch_size=1`, `grad_accum=16`, `max_seq_len=1024`.
3. Export merged GGUF (or adapter if supported by the runtime) and benchmark side-by-side against `qwen2.5:1.5b` + hybrid+rerank RAG using `scripts/run_phase12_experiments.py`.
