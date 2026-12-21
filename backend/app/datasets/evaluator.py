"""Detection-engine evaluation against labeled datasets (zero threshold tuning)."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.detection.engine import seed_default_rules
from app.models.datasets import DatasetEvaluation, DatasetRecord, DatasetRegistry
from app.models.detection import DetectionRule
from app.models.foundation import AuditLog


def _assess_rule_applicability(
    events: list[dict[str, Any]],
    rule: DetectionRule,
) -> tuple[str, str]:
    """
    Determine honestly whether a dataset slice contains compatible telemetry for
    a given production detection rule. Never fabricates compatibility.
    Returns ("APPLICABLE", reason) or ("NOT_APPLICABLE", reason).
    """
    if not events:
        return "NOT_APPLICABLE", "No labeled records available to evaluate."

    sources = {str(e.get("source_system") or "").lower() for e in events if e.get("source_system")}
    cats = {str(e.get("event_category") or "").lower() for e in events if e.get("event_category")}
    has_ip = any(e.get("source_ip") or e.get("destination_ip") for e in events)
    has_ts = any(e.get("timestamp") for e in events)
    has_proc_or_user = any(e.get("process_name") or e.get("username") for e in events)
    key = rule.rule_key
    cond = rule.conditions or {}
    target_sources = {s.lower() for s in (cond.get("source_systems") or [])}
    target_cats = {c.lower() for c in (cond.get("event_categories") or [])}

    # Pre-split numeric ML flow CSVs / metadata manifests lack host & signature telemetry.
    if not has_ip and not has_ts and not has_proc_or_user and sources <= {"dataset_benchmark"}:
        return (
            "NOT_APPLICABLE",
            "Dataset lacks IP addresses, timestamps, process/user context, and native log/IDS signatures.",
        )

    if target_sources and not (sources & target_sources):
        return (
            "NOT_APPLICABLE",
            f"Rule requires source_system in {sorted(target_sources)}; dataset contains {sorted(sources) or ['unknown']}.",
        )

    if key == "RULE-SSH-BRUTE-FORCE":
        if sources & {"linux_auth", "linux_syslog", "wazuh"} or cats & {"ssh_auth_failure", "ssh_invalid_user", "ssh_auth_success", "syslog"}:
            return "APPLICABLE", "Linux/Wazuh SSH authentication telemetry present."
        return "NOT_APPLICABLE", "Dataset does not contain SSH authentication log telemetry."

    if key == "RULE-WINDOWS-FAILED-LOGON":
        if sources & {"windows_security", "sysmon", "wazuh"} or "authentication_failure" in cats:
            return "APPLICABLE", "Windows Security/EVTX logon telemetry present."
        return "NOT_APPLICABLE", "Dataset does not contain Windows Security EventID 4625/logon telemetry."

    if key == "RULE-SUSPICIOUS-POWERSHELL":
        if sources & {"windows_security", "sysmon", "wazuh"} or "suspicious_powershell" in cats:
            return "APPLICABLE", "Windows/Sysmon process/command-line telemetry present."
        return "NOT_APPLICABLE", "Dataset does not contain Windows/Sysmon command-line telemetry."

    if key == "RULE-FILE-INTEGRITY":
        if sources & {"sysmon", "wazuh"} or cats & {"file_modification", "syscheck", "fim"}:
            return "APPLICABLE", "Sysmon/Wazuh host or file-integrity telemetry present."
        return "NOT_APPLICABLE", "Dataset does not contain FIM/Sysmon file-event telemetry."

    if key == "RULE-PRIVILEGE-SUDO":
        if sources & {"linux_auth", "linux_syslog", "wazuh"} or "linux_sudo" in cats:
            return "APPLICABLE", "Linux authentication/sudo telemetry present."
        return "NOT_APPLICABLE", "Dataset does not contain Linux sudo telemetry."

    if key == "RULE-NETWORK-SCAN":
        if "suricata" in sources or (target_cats and (cats & target_cats)):
            return "APPLICABLE", "Suricata/IDS signature telemetry present."
        return "NOT_APPLICABLE", "Dataset does not contain Suricata IDS scan signatures."

    if key == "RULE-SUSPICIOUS-NETWORK":
        if sources & {"suricata", "wazuh", "sysmon"} and has_ip:
            return "APPLICABLE", "Network/IDS/C2 telemetry with IP indicators present."
        return "NOT_APPLICABLE", "Dataset lacks Suricata/Wazuh/Sysmon network telemetry with IP indicators."

    return "APPLICABLE", "Default rule applicability."


def _record_triggers_rule(ev: dict[str, Any], rule: DetectionRule) -> bool:
    """
    Evaluate an existing SAFE_WITH_ME rule faithfully against a single normalized
    dataset event WITHOUT modifying production rule thresholds.
    """
    cond = rule.conditions or {}
    rule_type = cond.get("rule_type", "keyword_match")
    cat = str(ev.get("event_category") or "").lower()
    src = str(ev.get("source_system") or "").lower()
    desc = str(ev.get("description") or "").lower()
    haystack = f"{desc} {cat}"

    if rule_type == "threshold":
        target_cats = {c.lower() for c in cond.get("event_categories", [])}
        return bool(target_cats and cat in target_cats)

    if rule_type == "keyword_match":
        target_sources = {s.lower() for s in cond.get("source_systems", [])}
        if target_sources and src not in target_sources:
            return False
        target_cats = {c.lower() for c in cond.get("event_categories", [])}
        keywords = [kw.lower() for kw in (cond.get("keywords") or [])]
        cat_match = bool(target_cats and cat in target_cats)
        kw_match = bool(keywords and any(kw in haystack for kw in keywords))
        return cat_match or kw_match

    if rule_type == "network_or_ti":
        keywords = [kw.lower() for kw in (cond.get("keywords") or [])]
        return any(kw in haystack for kw in keywords)

    return False


def _calc_metrics(tp: int, fp: int, tn: int, fn: int) -> dict[str, float | None]:
    total = tp + fp + tn + fn
    precision = tp / (tp + fp) if (tp + fp) > 0 else None
    recall = tp / (tp + fn) if (tp + fn) > 0 else None
    f1 = (
        (2 * precision * recall) / (precision + recall)
        if (precision is not None and recall is not None and (precision + recall) > 0)
        else None
    )
    accuracy = (tp + tn) / total if total > 0 else None
    fpr = fp / (fp + tn) if (fp + tn) > 0 else None
    return {
        "precision": round(precision, 4) if precision is not None else None,
        "recall": round(recall, 4) if recall is not None else None,
        "f1_score": round(f1, 4) if f1 is not None else None,
        "accuracy": round(accuracy, 4) if accuracy is not None else None,
        "false_positive_rate": round(fpr, 4) if fpr is not None else None,
    }


def evaluate_detection_rules_on_dataset(
    db: Session,
    dataset: DatasetRegistry,
    *,
    split: str = "test",
    actor: str = "dataset_evaluator",
) -> DatasetEvaluation:
    """
    Evaluate all enabled SAFE_WITH_ME detection rules against labeled records.
    Positive class = {malicious, suspicious}; Negative class = {benign}.
    Records labeled `unknown` are explicitly excluded and counted.
    """
    seed_default_rules(db)
    rules = list(
        db.scalars(
            select(DetectionRule)
            .where(DetectionRule.enabled.is_(True))
            .order_by(DetectionRule.rule_key)
        ).all()
    )

    stmt = select(DatasetRecord).where(DatasetRecord.dataset_id == dataset.id)
    if split != "all":
        stmt = stmt.where(DatasetRecord.split == split)
    records = list(db.scalars(stmt).all())

    # If the caller requested `test` before splits exist, fall back explicitly to `all`.
    effective_split = split
    limitations: list[str] = []
    if not records and split != "all":
        effective_split = "all"
        records = list(
            db.scalars(select(DatasetRecord).where(DatasetRecord.dataset_id == dataset.id)).all()
        )
        limitations.append(
            f"No records assigned to split '{split}'; evaluated on all stored records instead."
        )

    if dataset.verification_status != "VERIFIED":
        limitations.append(
            f"Dataset verification_status is '{dataset.verification_status}'. "
            "Results are informational only and NOT eligible for primary benchmark claims."
        )
    if dataset.source_kind == "synthetic":
        limitations.append(
            "Dataset is synthetic; metrics do not generalize to real-world SOC traffic."
        )

    labeled_events: list[tuple[DatasetRecord, bool, dict[str, Any]]] = []
    excluded_unknown = 0
    for rec in records:
        label = rec.normalized_label
        if label == "unknown":
            excluded_unknown += 1
            continue
        is_positive = label in {"malicious", "suspicious"}
        labeled_events.append((rec, is_positive, rec.normalized_event or {}))

    ev_dicts = [e for _, _, e in labeled_events]
    # Assess applicability against the dataset's full telemetry schema (not just one slice)
    # so a benign-only test fold on an SSH dataset still evaluates TN/FP accurately.
    dataset_schema_events = (
        ev_dicts
        if effective_split == "all"
        else [
            r.normalized_event or {}
            for r in db.scalars(
                select(DatasetRecord).where(DatasetRecord.dataset_id == dataset.id).limit(2000)
            ).all()
        ]
    )
    applicability: dict[str, tuple[str, str]] = {
        rule.rule_key: _assess_rule_applicability(dataset_schema_events, rule) for rule in rules
    }
    applicable_rules = [r for r in rules if applicability[r.rule_key][0] == "APPLICABLE"]
    not_applicable_count = len(rules) - len(applicable_rules)

    pos_count = sum(1 for _, is_pos, _ in labeled_events if is_pos)
    neg_count = len(labeled_events) - pos_count
    if labeled_events and pos_count > 0 and neg_count > 0:
        pos_ratio = pos_count / len(labeled_events)
        if pos_ratio > 0.80 or pos_ratio < 0.20:
            limitations.append(
                f"Severe class imbalance in evaluated slice: positive={pos_count} ({pos_ratio * 100:.1f}%), "
                f"negative={neg_count} ({(1 - pos_ratio) * 100:.1f}%)."
            )

    tp = fp = tn = fn = 0
    per_rule: dict[str, dict[str, int]] = defaultdict(lambda: {"tp": 0, "fp": 0, "tn": 0, "fn": 0})

    for _, is_positive, ev in labeled_events:
        any_hit = False
        for rule in applicable_rules:
            hit = _record_triggers_rule(ev, rule)
            if hit:
                any_hit = True
            if is_positive and hit:
                per_rule[rule.rule_key]["tp"] += 1
            elif not is_positive and hit:
                per_rule[rule.rule_key]["fp"] += 1
            elif not is_positive and not hit:
                per_rule[rule.rule_key]["tn"] += 1
            else:
                per_rule[rule.rule_key]["fn"] += 1

        if applicable_rules:
            if is_positive and any_hit:
                tp += 1
            elif not is_positive and any_hit:
                fp += 1
            elif not is_positive and not any_hit:
                tn += 1
            else:
                fn += 1

    if not applicable_rules:
        overall = {
            "precision": None,
            "recall": None,
            "f1_score": None,
            "accuracy": None,
            "false_positive_rate": None,
        }
        limitations.append(
            f"All {len(rules)} production detection rules are NOT_APPLICABLE to this dataset schema; "
            "aggregate Precision/Recall/F1/Accuracy/FPR are intentionally reported as N/A."
        )
    else:
        overall = _calc_metrics(tp, fp, tn, fn)
        if (tp + fn) == 0:
            limitations.append("Zero positive (malicious/suspicious) records in evaluated slice; Recall undefined.")
        if (fp + tn) == 0:
            limitations.append("Zero negative (benign) records in evaluated slice; FPR undefined.")
        if not_applicable_count > 0:
            limitations.append(
                f"{not_applicable_count}/{len(rules)} rule(s) marked NOT_APPLICABLE for this telemetry type "
                f"and excluded from aggregate firing."
            )

    per_rule_results = []
    for rule in rules:
        status_flag, reason = applicability[rule.rule_key]
        if status_flag == "NOT_APPLICABLE":
            per_rule_results.append(
                {
                    "rule_key": rule.rule_key,
                    "name": rule.name,
                    "severity": rule.severity,
                    "status": "NOT_APPLICABLE",
                    "applicability_reason": reason,
                    "tp": 0,
                    "fp": 0,
                    "tn": 0,
                    "fn": 0,
                    "precision": None,
                    "recall": None,
                    "f1_score": None,
                    "accuracy": None,
                    "false_positive_rate": None,
                }
            )
        else:
            c = per_rule[rule.rule_key]
            m = _calc_metrics(c["tp"], c["fp"], c["tn"], c["fn"])
            per_rule_results.append(
                {
                    "rule_key": rule.rule_key,
                    "name": rule.name,
                    "severity": rule.severity,
                    "status": "APPLICABLE",
                    "applicability_reason": reason,
                    **c,
                    **m,
                }
            )

    evaluation = DatasetEvaluation(
        dataset_id=dataset.id,
        split_evaluated=effective_split,
        is_primary_eligible=(
            dataset.verification_status == "VERIFIED"
            and dataset.source_kind == "public_benchmark"
            and effective_split == "test"
            and len(applicable_rules) > 0
        ),
        records_evaluated=len(labeled_events) if applicable_rules else 0,
        excluded_unknown_labels=excluded_unknown,
        precision=overall["precision"],
        recall=overall["recall"],
        f1_score=overall["f1_score"],
        accuracy=overall["accuracy"],
        false_positive_rate=overall["false_positive_rate"],
        confusion_matrix={"tp": tp, "fp": fp, "tn": tn, "fn": fn},
        per_rule_results=per_rule_results,
        limitations=limitations,
    )
    db.add(evaluation)
    db.add(
        AuditLog(
            actor=actor,
            action="dataset.evaluate",
            resource_type="dataset_registry",
            resource_id=dataset.id,
            outcome="success",
            details=(
                f"split={effective_split} evaluated={evaluation.records_evaluated} "
                f"tp={tp} fp={fp} tn={tn} fn={fn}"
            ),
        )
    )
    db.commit()
    db.refresh(evaluation)
    return evaluation


def build_ai_evaluation_examples(
    db: Session,
    dataset: DatasetRegistry,
    *,
    split: str = "test",
    limit: int = 50,
) -> list[dict[str, Any]]:
    """
    Structured interface preparing labeled records for future Phases 7–8 AI
    evaluation/fine-tuning without executing any training here.
    Labels are serialized as passive data fields, never as system instructions.
    """
    stmt = select(DatasetRecord).where(DatasetRecord.dataset_id == dataset.id)
    if split != "all":
        stmt = stmt.where(DatasetRecord.split == split)
    records = list(db.scalars(stmt.order_by(DatasetRecord.row_index).limit(limit)).all())

    examples: list[dict[str, Any]] = []
    for rec in records:
        ev = rec.normalized_event or {}
        examples.append(
            {
                "record_id": rec.id,
                "dataset_name": dataset.name,
                "dataset_version": dataset.version,
                "huggingface_repo_id": dataset.huggingface_repo_id,
                "verification_status": dataset.verification_status,
                "split": rec.split,
                "ground_truth": {
                    "original_label": rec.original_label,
                    "normalized_label": rec.normalized_label,
                    "label_source": rec.label_source,
                },
                "evidence_input": {
                    "timestamp": ev.get("timestamp"),
                    "source_system": ev.get("source_system"),
                    "source_ip": ev.get("source_ip"),
                    "destination_ip": ev.get("destination_ip"),
                    "protocol": ev.get("protocol"),
                    "event_category": ev.get("event_category"),
                    "description": ev.get("description"),
                },
                "expected_analysis_template": {
                    "classification": rec.normalized_label,
                    "observed_evidence_fields": [k for k, v in ev.items() if v is not None],
                    "note": "Advisory placeholder for Phase 7–8 human-reviewed reference answers.",
                },
            }
        )
    return examples
