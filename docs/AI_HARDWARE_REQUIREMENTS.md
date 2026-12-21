# SAFE_WITH_ME — AI Hardware Requirements & Compatibility Assessment

**Project:** SAFE_WITH_ME — AI-Powered Security Operations and Threat Intelligence Platform  
**Status:** Phase 0 Assessment (based on real host inspection)

---

## 1. Observed Host Hardware Profile

| Component | Observed Value |
|---|---|
| Operating System | Microsoft Windows 11 Pro (Version 10.0.26300, Build 26300, 64-bit) |
| CPU | 12th Gen Intel(R) Core(TM) i5-12450HX (8 cores / 12 logical processors, 2400 MHz base) |
| System RAM | ~31.71 GiB total (~17.57 GiB free at inspection time) |
| Dedicated GPU | NVIDIA GeForce RTX 3050 6GB Laptop GPU (6144 MiB / 6.0 GiB VRAM, 35W power cap) |
| Integrated GPU | Intel(R) UHD Graphics |
| NVIDIA Driver / CUDA | Driver 581.86 / Driver max CUDA 13.0 (`nvcc` CUDA Toolkit not installed) |
| Disk Free (C:) | 215.12 GiB free of 475.86 GiB (260.74 GiB used) |

> Note: Windows `Win32_VideoController.AdapterRAM` is a 32-bit field and caps at ~4 GiB (`4293918720` bytes). The authoritative VRAM measurement comes from `nvidia-smi`: **6144 MiB**.

---

## 2. Model Size & Quantization Recommendations

| Model | Role | Quantized Size (Q4_K_M) | Inference on RTX 3050 6GB | Local Fine-Tuning (QLoRA 4-bit) | Recommendation |
|---|---|---|---|---|---|
| `Qwen2.5-0.5B-Instruct` | Smoke-test / fallback | ~0.4 GB | Very fast, trivial VRAM | Very easy (~2–3 GB VRAM) | Pipeline smoke tests |
| **`Qwen2.5-1.5B-Instruct`** | **Primary research & local fine-tuning model** | ~1.0 GB | Fast, ample headroom for KV cache & embeddings | **Feasible** (`bs=1`, grad accum 16, `seq_len=512..1024`, grad checkpointing) | **Recommended baseline + fine-tuned model** |
| `Qwen2.5-3B-Instruct` | Optional stronger inference model | ~2.0 GB | Comfortable for inference | Tight on 6 GB VRAM (use WSL2 or Colab/Kaggle T4 for `seq_len >= 1024`) | Secondary comparison / external training |
| `Qwen2.5-7B-Instruct` | Not primary for 6 GB laptop GPU | ~4.7 GB | Borderline; WDDM overhead + KV cache often spills to CPU RAM | Not practical reliably on 6 GB VRAM | Only if using external GPU (16 GB+) |

Do **not** train a language model from scratch. Keep the original pretrained Qwen weights untouched and store LoRA adapters separately.

---

## 3. Recommended Local Inference & Evaluation Runtimes

1. **SOC Runtime (Phase 4+):** **Ollama** running quantized GGUF (`Q4_K_M`) models for low-latency local serving. *(Not yet installed on this host.)*
2. **Controlled A/B Research Evaluation (Phase 8):** **Hugging Face Transformers + PEFT** running both **Model A (Base Qwen + RAG)** and **Model B (Base Qwen + LoRA Adapter + RAG)** under identical tokenization, quantization, prompting, and decoding parameters.

### Adapter Compatibility Warning (Ollama vs. PEFT)

Ollama **cannot** directly load arbitrary Hugging Face PEFT LoRA `.safetensors` directories as-is. Two validated integration paths exist:

1. **LoRA-to-GGUF adapter export:** Use `llama.cpp`'s `convert_lora_to_gguf.py` and attach the adapter via `ADAPTER` in an Ollama `Modelfile`. Requires exact base model architecture/version match.
2. **Merge and quantize:** Merge the LoRA adapter into the FP16 base model (`merge_and_unload()`), convert to GGUF, quantize to `Q4_K_M`, and import into Ollama as a separate model tag (never overwriting the base tag).
3. **Direct Transformers + PEFT runtime:** Load the base model once and toggle/attach the adapter for Model B during backend evaluation and optional live comparison.

Compatibility must be verified experimentally in Phase 7 before assuming Ollama adapter import succeeds.

---

## 4. Recommended LoRA / QLoRA Configuration (6 GB VRAM Tier)

Starting experimental configuration for **Qwen2.5-1.5B-Instruct**:

| Parameter | Initial Value | Notes |
|---|---|---|
| Method | QLoRA (4-bit NF4, double quant) | Reduces base weight memory substantially |
| Compute dtype | `float16` (or `bfloat16` if verified on driver/PyTorch) | Ampere `sm_86` supports both |
| Per-device train batch size | `1` | Keeps activation memory bounded |
| Gradient accumulation steps | `16` | Effective batch size = 16 |
| Max sequence length | `512` (increase to `1024` only after VRAM test) | Long contexts quickly dominate VRAM |
| LoRA rank (`r`) | `8` (or `16` if VRAM permits) | Good capacity/memory trade-off |
| LoRA alpha | `16` (2× rank) | Standard scaling starting point |
| LoRA dropout | `0.05` | Regularization for small datasets |
| Gradient checkpointing | `True` | Essential on 6 GB VRAM |
| Optimizer | `paged_adamw_8bit` (if `bitsandbytes` works) or `adamw_torch` | Fallback avoids Windows `bitsandbytes` issues |
| Target modules | `q_proj, k_proj, v_proj, o_proj` (expand to MLP if headroom permits) | Attention-only lowers memory first |

---

## 5. Expected Resource Limitations & Mitigations

- **6 GB VRAM ceiling with Windows WDDM:** Windows reserves VRAM for desktop rendering. Always run a short training smoke test first (`max_steps=5`) and monitor `nvidia-smi`.
- **35W Laptop GPU power limit:** Training epochs will be slower than desktop GPUs. Keep datasets focused, high-quality, and well-curated rather than oversized.
- **No `nvcc` installed locally:** Prebuilt PyTorch CUDA wheels bundle the required runtime libraries; a separate CUDA Toolkit is only needed if compiling custom extensions from source.
- **Windows `bitsandbytes` compatibility:** While newer `bitsandbytes` releases support Windows CUDA, **WSL2 (Ubuntu)** or **optional Google Colab / Kaggle T4 (16 GB VRAM)** remain cleaner fallbacks for QLoRA training.
- **Optional External Training Workflow:** Keep dataset JSONL files, prompts, and training configs portable so the exact same training script can run on Colab/Kaggle without making any cloud service mandatory.

---

## 6. Storage Budget Estimate

| Artifact | Approximate Disk Size |
|---|---|
| Python venv + PyTorch CUDA + Transformers + ChromaDB | ~6–10 GB |
| Node.js `node_modules` (frontend) | ~0.3–0.6 GB |
| Docker images (PostgreSQL, optional Wazuh/Suricata later) | ~2–15 GB |
| Qwen2.5-1.5B-Instruct (FP16 HF + Q4_K_M GGUF) | ~4–5 GB |
| Qwen2.5-3B-Instruct (optional Q4_K_M) | ~2 GB |
| Embeddings model (`all-MiniLM-L6-v2` or `BAAI/bge-small-en-v1.5`) | ~0.1–0.2 GB |
| LoRA adapters & checkpoints | ~0.2–2 GB |
| **Total estimated** | **~15–35 GB** (well within ~196 GiB free) |
