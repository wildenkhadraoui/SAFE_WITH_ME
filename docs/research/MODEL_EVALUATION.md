# SAFE_WITH_ME — Model Evaluation Summary

Historical Phase 7 & 12 evidence: [PHASE7_IMPLEMENTATION_REPORT.md](../PHASE7_IMPLEMENTATION_REPORT.md), [AI_EVALUATION_METHODOLOGY.md](../AI_EVALUATION_METHODOLOGY.md), [PHASE12_IMPLEMENTATION_REPORT.md](../PHASE12_IMPLEMENTATION_REPORT.md), [PHASE12_1_ACCEPTANCE_REPORT.md](../phase12_1/PHASE12_1_ACCEPTANCE_REPORT.md).

- **Model Evaluated:** `qwen2.5:1.5b` (Ollama local runtime, ~98 tok/s).
- **Deterministic Evaluation (No LLM-as-Judge):** `ai_eval_v1.jsonl` (20 cases: `train=2`, `test=10`, `security_test=6`, zero overlap).
- **Key Measured Gains (Phase 7 4-Way Ablation, `no_rag` → `hybrid_rag_v2`):**
  - Hallucination rate: **`10% → 0%`**
  - Evidence grounding: **`70% → 85%`**
  - Uncertainty calibration: **`40% → 70%`**
  - Autonomous action violations: **`0%`**
- **Phase 12 v3 Finding:** Larger `prompt_v3` caused placeholder filename leakage (`exact_filename.md`) in `no_rag_v3`; Phase 12.1 retained compact v2 rules inside `SOC_SYSTEM_PROMPT`. Citations improved **`0% → 80%`** with hybrid RAG enabled.
- **A/B Fine-Tuned Model Comparison:** Not yet executed — fine-tuning was honestly deferred because `train=2` isolated examples is far below the ≥500–1,000 needed for credible LoRA/QLoRA training.
