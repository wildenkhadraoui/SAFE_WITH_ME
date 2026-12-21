# SAFE_WITH_ME — AI Training & Research Workspace

This directory is reserved for **Phases 6–8** of SAFE_WITH_ME:

- `dataset/` — Curated, license-verified cybersecurity investigation datasets (raw/private excluded via `.gitignore`).
- `dataset_builder/` — Data preparation and schema conversion scripts.
- `dataset_validator/` — Schema, duplicate, leakage, and class-distribution validation.
- `fine_tuning/` — Configurable LoRA/QLoRA fine-tuning pipeline (keeps base Qwen weights frozen and stores adapters separately).
- `evaluation/` — Controlled A/B comparison (`Base Qwen + RAG` vs `Fine-tuned Qwen + RAG`).
- `checkpoints/` — Local training checkpoints (ignored by Git).
- `reports/` — Generated dataset quality and evaluation reports.

**Current status:** Pending (Phase 1 Foundation complete; no training or evaluation has been executed yet).

See [../docs/AI_HARDWARE_REQUIREMENTS.md](../docs/AI_HARDWARE_REQUIREMENTS.md) for hardware-aware training guidance (RTX 3050 6GB Laptop GPU → `Qwen2.5-1.5B-Instruct` with 4-bit QLoRA recommended).
