# SAFE_WITH_ME — LoRA / QLoRA Fine-Tuning Feasibility Study

**Date:** 2026-12-20  
**Decision:** **DEFER fine-tuning in Phase 7.** Do **not** execute training until a larger human-reviewed training corpus exists AND optimized `qwen2.5:3b` / RAG baselines have been measured.

---

## 1. Hardware Assessment

| Resource | Measured Value | Impact on Local Fine-Tuning |
|---|---|---|
| **GPU** | NVIDIA GeForce RTX 3050 **6 GB** Laptop GPU (`6,144 MiB`) | Supports **QLoRA (4-bit NF4)** for `1.5B` with `batch_size=1`, `grad_accum=16`, `max_seq_len=512`, `lora_r=8`, gradient checkpointing. `3B` QLoRA is tight; `7B` is infeasible locally without heavy offloading. |
| **System RAM** | `31.71 GiB` | Plenty for CPU data prep, tokenization, and checkpoint saving. |
| **OS** | Windows 11 Pro (Python 3.11.9) | **`bitsandbytes` NF4 QLoRA is significantly more reliable under WSL2 / Linux CUDA** than native Windows. Native Windows `pip` often hits CUDA/compiler friction. |
| **Disk Free** | `~215 GiB` | Sufficient for base model weights, LoRA adapters (~20–80 MB), and checkpoints. |

## 2. Dataset Readiness Gap

- **Current AI evaluation dataset (`ai_eval_v1.jsonl`):** 20 total records (`2 train`, `2 validation`, `10 test`, `6 security_test`) — **designed for evaluation, NOT fine-tuning**.
- **Phase 6 tabular benchmarks (`UNSW-NB15`):** Numeric flow stats lacking analyst prose, MITRE reasoning, or raw log evidence.
- **Minimum practical corpus for meaningful QLoRA:** **≥500–1,000 diverse, human-reviewed** JSONL examples covering real/sanitized host logs, alert triage, false positives, and uncertainty phrasing — with strict train/val/test separation. Fine-tuning on tiny synthetic sets risks severe **overfitting and catastrophic forgetting**.

## 3. Runtime Compatibility Risk (PEFT → Ollama)

- Ollama **does not load arbitrary PyTorch PEFT/Hugging Face LoRA adapters natively** without converting/merging adapters into GGUF format (via `llama.cpp` `convert_lora_to_gguf.py` or merging + quantizing to `Q4_K_M`).
- Evaluation of raw base vs LoRA-adapted weights should be conducted in **Hugging Face Transformers + PEFT** (under WSL2/Linux or optional Colab T4) so both models run under identical conditions.

## 4. Recommended Decision Path

1. **Now (Phase 7):** Use `qwen2.5:1.5b` + hybrid RAG (`ChromaDB` + ONNX `all-MiniLM-L6-v2`) + optimized `prompt_v2` (zero GPU training cost, instant KB updates without retraining).
2. **Next low-cost experiment:** Pull and benchmark **`qwen2.5:3b`** (`~1.9 GB`) against `ai_eval_v1.jsonl` to see how much reasoning/MITRE accuracy improves purely from model capacity + RAG.
3. **Only if RAG + prompt + `3B` plateau:** Build a ≥500-example licensed/human-reviewed SFT dataset and run **QLoRA on `Qwen2.5-1.5B-Instruct`** (4-bit NF4, `r=8`, `alpha=16`, `lr=2e-4`, `epochs=2–3`) in **WSL2 Ubuntu or Google Colab T4** — comparing **Base + RAG** vs **QLoRA + RAG** strictly on held-out `test` data.
