"""Reproducible RAG evaluation framework measuring real retrieval and grounding metrics."""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.rag.service import RAGService
from app.services.ai.ai_service import AIService


@dataclass(frozen=True)
class EvalCase:
    id: str
    category: str
    question: str
    expected_sources: list[str]
    expected_keywords: list[str]


DEFAULT_EVAL_CASES: list[EvalCase] = [
    EvalCase(
        id="ssh_bf",
        category="SSH Brute Force",
        question="How should an analyst investigate repeated SSH brute-force failures and a subsequent accepted login?",
        expected_sources=["playbook_ssh_brute_force.md", "safe_with_me_detection_rules.md", "mitre_attack_reference.md"],
        expected_keywords=["ssh", "T1110", "source_ip", "authorized_keys"],
    ),
    EvalCase(
        id="powershell",
        category="Suspicious PowerShell",
        question="What flags indicate suspicious PowerShell execution and which Sysmon Event IDs should be reviewed?",
        expected_sources=["playbook_suspicious_powershell.md", "mitre_attack_reference.md", "safe_with_me_detection_rules.md"],
        expected_keywords=["EncodedCommand", "T1059.001", "Sysmon", "4104"],
    ),
    EvalCase(
        id="network_scan",
        category="Network Scanning",
        question="How do Suricata alerts identify network scanning (T1046) and what false positives are common?",
        expected_sources=["playbook_network_and_c2.md", "safe_with_me_detection_rules.md", "mitre_attack_reference.md"],
        expected_keywords=["T1046", "Suricata", "scanner", "scan"],
    ),
    EvalCase(
        id="suspicious_c2",
        category="Suspicious Network / C2",
        question="How should analysts triage suspicious C2 beacon traffic and local threat intelligence matches?",
        expected_sources=["playbook_network_and_c2.md", "safe_with_me_detection_rules.md", "mitre_attack_reference.md"],
        expected_keywords=["T1071", "IOC", "beacon", "false positive"],
    ),
    EvalCase(
        id="mitre_sudo",
        category="MITRE ATT&CK / Sudo",
        question="Which MITRE ATT&CK technique covers Linux sudo privilege escalation in SAFE_WITH_ME?",
        expected_sources=["mitre_attack_reference.md", "safe_with_me_mitre_mappings.md", "safe_with_me_detection_rules.md"],
        expected_keywords=["T1548.003", "sudo", "Privilege Escalation"],
    ),
    EvalCase(
        id="incident_ir",
        category="Incident Investigation",
        question="What are the four NIST incident response lifecycle phases and OWASP logging principles?",
        expected_sources=["nist_owasp_defensive_guide.md"],
        expected_keywords=["Preparation", "Detection and Analysis", "Containment", "UTC"],
    ),
    EvalCase(
        id="risk_score",
        category="Risk Score Interpretation",
        question="Explain the SAFE_WITH_ME EGAP 0-100 risk score formula, weights, and limitations.",
        expected_sources=["EGAP_RISK_SCORING.md"],
        expected_keywords=["0.30", "0.25", "0.20", "experimental"],
    ),
]


def run_rag_evaluation(
    db: Session,
    *,
    rag_service: RAGService,
    ai_service: AIService | None = None,
    mode: str = "hybrid",
    top_k: int = 3,
    run_generation: bool = False,
    output_path: Path | None = None,
) -> dict[str, Any]:
    """Execute real retrieval (and optional LLM grounding) evaluation without fabricating numbers."""
    case_results: list[dict[str, Any]] = []
    precisions: list[float] = []
    hit_rates: list[float] = []
    mrrs: list[float] = []
    keyword_coverages: list[float] = []
    citation_correctness_list: list[float] = []

    for case in DEFAULT_EVAL_CASES:
        t0 = time.perf_counter()
        hits = rag_service.search(db, query=case.question, mode=mode, top_k=top_k, min_score=0.0)
        retrieval_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        expected_set = {s.lower() for s in case.expected_sources}
        relevant_flags = [h.filename.lower() in expected_set for h in hits]
        p_at_k = sum(relevant_flags) / top_k if top_k > 0 else 0.0
        hit = 1.0 if any(relevant_flags) else 0.0
        rr = 0.0
        for rank, is_rel in enumerate(relevant_flags, start=1):
            if is_rel:
                rr = 1.0 / rank
                break

        combined_ctx = " ".join(h.content for h in hits).lower()
        kw_hits = [kw for kw in case.expected_keywords if kw.lower() in combined_ctx]
        kw_cov = len(kw_hits) / len(case.expected_keywords) if case.expected_keywords else 0.0

        gen_summary: dict[str, Any] | None = None
        if run_generation and ai_service is not None:
            res = ai_service.rag_chat(
                db,
                message=case.question,
                rag_service=rag_service,
                use_rag=True,
                retrieval_mode=mode,
                top_k=top_k,
                include_platform_context=False,
            )
            citations = res.get("citations") or []
            valid_files = {h.filename for h in hits}
            valid_cites = [c for c in citations if c.get("filename") in valid_files]
            cite_ratio = (len(valid_cites) / len(citations)) if citations else (0.0 if hits else 1.0)
            citation_correctness_list.append(cite_ratio)
            ans_text = (
                f"{res['response']['summary']} {res['response']['ai_interpretation']}"
            ).lower()
            ans_kw = [kw for kw in case.expected_keywords if kw.lower() in ans_text]
            gen_summary = {
                "fallback_used": res["fallback_used"],
                "latency_ms": res["latency_ms"],
                "citations_returned": len(citations),
                "citation_correctness": round(cite_ratio, 3),
                "answer_keyword_coverage": round(
                    len(ans_kw) / len(case.expected_keywords), 3
                ),
            }

        precisions.append(p_at_k)
        hit_rates.append(hit)
        mrrs.append(rr)
        keyword_coverages.append(kw_cov)

        case_results.append(
            {
                **asdict(case),
                "retrieval_ms": retrieval_ms,
                "precision_at_k": round(p_at_k, 3),
                "hit": bool(hit),
                "reciprocal_rank": round(rr, 3),
                "context_keyword_coverage": round(kw_cov, 3),
                "matched_keywords": kw_hits,
                "retrieved": [
                    {
                        "filename": h.filename,
                        "section": h.section,
                        "score": h.score,
                        "vector_score": h.vector_score,
                        "keyword_score": h.keyword_score,
                        "retrieval_mode": h.retrieval_mode,
                        "relevant": h.filename.lower() in expected_set,
                    }
                    for h in hits
                ],
                "generation": gen_summary,
            }
        )

    n = max(len(DEFAULT_EVAL_CASES), 1)
    report: dict[str, Any] = {
        "mode": mode,
        "top_k": top_k,
        "cases_evaluated": len(DEFAULT_EVAL_CASES),
        "generation_evaluated": run_generation,
        "metrics": {
            "mean_precision_at_k": round(sum(precisions) / n, 4),
            "hit_rate_at_k": round(sum(hit_rates) / n, 4),
            "mrr": round(sum(mrrs) / n, 4),
            "mean_context_keyword_coverage": round(sum(keyword_coverages) / n, 4),
            "mean_citation_correctness": (
                round(sum(citation_correctness_list) / len(citation_correctness_list), 4)
                if citation_correctness_list
                else None
            ),
        },
        "cases": case_results,
    }

    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    return report
