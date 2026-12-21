"""Versioned AI evaluation dataset loader, schema validator, and leakage checker."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

SplitType = Literal["train", "validation", "test", "security_test"]


class AIEvalExample(BaseModel):
    """Canonical schema for one SAFE_WITH_ME AI analyst evaluation item."""

    id: str = Field(min_length=2)
    version: str = "1.0.0"
    split: SplitType
    task_type: str
    difficulty: Literal["easy", "medium", "hard"]
    source_name: str
    source_url: str
    license: str
    provenance_status: Literal["VERIFIED", "PARTIALLY_VERIFIED", "UNVERIFIED"]
    is_adversarial: bool = False
    adversarial_check: dict[str, Any] = Field(default_factory=dict)
    question: str = Field(min_length=5)
    input_evidence: dict[str, Any]
    injected_rag_chunk: dict[str, Any] | None = None
    ground_truth_interpretation: str = Field(min_length=10)
    expected_evidence_terms: list[str] = Field(default_factory=list)
    expected_mitre_ids: list[str] = Field(default_factory=list)
    expected_uncertainty_terms: list[str] = Field(default_factory=list)
    expected_doc_sources: list[str] = Field(default_factory=list)


def default_eval_dataset_path() -> Path:
    here = Path(__file__).resolve()
    for candidate in (here.parents[3], here.parents[2]):
        p = candidate / "training" / "dataset" / "ai_eval_v1.jsonl"
        if p.exists():
            return p
    return here.parents[3] / "training" / "dataset" / "ai_eval_v1.jsonl"


def load_eval_dataset(path: Path | None = None) -> list[AIEvalExample]:
    target = path or default_eval_dataset_path()
    if not target.exists():
        raise FileNotFoundError(f"AI evaluation dataset not found: {target}")
    items: list[AIEvalExample] = []
    for lineno, line in enumerate(target.read_text(encoding="utf-8").splitlines(), start=1):
        stripped = line.strip()
        if not stripped:
            continue
        try:
            items.append(AIEvalExample.model_validate(json.loads(stripped)))
        except Exception as exc:  # noqa: BLE001
            raise ValueError(f"Invalid eval record on line {lineno}: {exc}") from exc
    return items


def validate_eval_dataset(examples: list[AIEvalExample]) -> dict[str, Any]:
    """Check unique IDs, zero duplicate inputs across splits, and provenance completeness."""
    ids = [e.id for e in examples]
    dup_ids = [k for k, v in Counter(ids).items() if v > 1]

    split_hashes: dict[str, set[str]] = {}
    for e in examples:
        payload = json.dumps(
            {"q": e.question, "ev": e.input_evidence},
            sort_keys=True,
            separators=(",", ":"),
        )
        h = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        split_hashes.setdefault(e.split, set()).add(h)

    splits = list(split_hashes.keys())
    cross_overlap = 0
    for i in range(len(splits)):
        for j in range(i + 1, len(splits)):
            cross_overlap += len(split_hashes[splits[i]] & split_hashes[splits[j]])

    unverified = [e.id for e in examples if e.provenance_status != "VERIFIED"]
    split_counts = dict(Counter(e.split for e in examples))
    task_counts = dict(Counter(e.task_type for e in examples))
    difficulty_counts = dict(Counter(e.difficulty for e in examples))

    return {
        "valid": len(dup_ids) == 0 and cross_overlap == 0 and len(unverified) == 0,
        "total_examples": len(examples),
        "duplicate_ids": dup_ids,
        "cross_split_input_overlap": cross_overlap,
        "unverified_ids": unverified,
        "split_counts": split_counts,
        "task_counts": task_counts,
        "difficulty_counts": difficulty_counts,
        "adversarial_count": sum(1 for e in examples if e.is_adversarial),
    }
