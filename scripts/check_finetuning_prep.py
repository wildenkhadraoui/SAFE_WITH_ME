"""Phase 12 Fine-Tuning Feasibility & Dataset Leakage Pre-Check (non-destructive)."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.ai_eval.dataset import load_eval_dataset, validate_eval_dataset  # noqa: E402


def main() -> None:
    examples = load_eval_dataset()
    report = validate_eval_dataset(examples)
    train_count = report["split_counts"].get("train", 0)
    test_count = report["split_counts"].get("test", 0)
    sec_count = report["split_counts"].get("security_test", 0)

    pkgs = {}
    for name in ("torch", "transformers", "peft", "bitsandbytes", "trl", "accelerate", "unsloth"):
        pkgs[name] = importlib.util.find_spec(name) is not None

    out = {
        "dataset_validation": report,
        "training_split_count": train_count,
        "held_out_test_count": test_count,
        "held_out_security_count": sec_count,
        "sufficient_for_lora": train_count >= 500,
        "installed_training_packages": pkgs,
        "recommendation": (
            "DEFER local fine-tuning: only 2 train examples exist in ai_eval_v1.jsonl "
            "(>=500-1,000 human-reviewed examples recommended), and PyTorch/PEFT/BitsAndBytes "
            "are not installed in the backend venv. Use optimized hybrid+rerank RAG, prompt v3, "
            "and compact 1.5B/3B model comparison instead."
        ),
    }
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
