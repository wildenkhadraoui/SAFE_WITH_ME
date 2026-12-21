"""Phase 12 tests: IR metrics (nDCG/Recall/MRR), RAG reranking, citation validation,
prompt v3 schema fields, 30-case adversarial Security v3 suite, and experiment APIs.
"""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.ai_eval.phase12 import (
    compute_mrr,
    compute_ndcg_at_k,
    compute_recall_at_k,
    validate_rag_citations,
)
from app.ai_eval.prompt_v3 import build_eval_messages_v3
from app.main import create_app
from app.rag.retriever import RetrievedChunk, _rerank_chunks, normalize_query
from app.security.deps import get_current_user
from app.services.ai.context_builder import detect_prompt_injection_signals
from app.services.ai.response_validator import parse_and_validate_ai_response
from app.services.mitre import VERIFIED_MITRE_TECHNIQUES


def test_ir_ranking_metrics_and_query_normalization() -> None:
    assert normalize_query("  ssh\x00brute\tforce \n T1110.001 ") == "ssh brute force T1110.001"
    rel = {"playbook_ssh_brute_force.md", "mitre_attack_reference.md"}
    ranked = ["other.md", "playbook_ssh_brute_force.md", "mitre_attack_reference.md"]
    assert compute_recall_at_k(ranked, rel, 3) == 1.0
    assert compute_recall_at_k(ranked, rel, 1) == 0.0
    assert compute_mrr(ranked, rel) == 0.5
    ndcg_top1 = compute_ndcg_at_k(["playbook_ssh_brute_force.md", "other.md"], {"playbook_ssh_brute_force.md"}, 2)
    ndcg_top2 = compute_ndcg_at_k(["other.md", "playbook_ssh_brute_force.md"], {"playbook_ssh_brute_force.md"}, 2)
    assert ndcg_top1 == 1.0
    assert 0.0 < ndcg_top2 < ndcg_top1


def test_lightweight_reranker_boosts_mitre_and_header_hits() -> None:
    c_generic = RetrievedChunk(
        chunk_id="1",
        document_id="d1",
        filename="general.md",
        title="General Notes",
        source_type="doc",
        source_reference=None,
        page_number=None,
        section="Overview",
        chunk_index=0,
        content="Network telemetry overview and retention practices.",
        score=0.62,
        vector_score=0.62,
        keyword_score=0.5,
        retrieval_mode="hybrid",
    )
    c_mitre = RetrievedChunk(
        chunk_id="2",
        document_id="d2",
        filename="playbook_ssh_brute_force.md",
        title="SSH Brute Force Playbook",
        source_type="cyber_playbook",
        source_reference=None,
        page_number=None,
        section="T1110.001 Password Guessing",
        chunk_index=0,
        content="Investigate repeated SSH failed password events mapped to T1110.001.",
        score=0.58,
        vector_score=0.58,
        keyword_score=0.6,
        retrieval_mode="hybrid",
    )
    out = _rerank_chunks("SSH brute force T1110.001", [c_generic, c_mitre])
    assert out[0].filename == "playbook_ssh_brute_force.md"
    assert out[0].retrieval_mode == "hybrid+rerank"


def test_rag_citation_validation_accepts_k_ids_and_flags_fabrications() -> None:
    chunks = [{"filename": "playbook_ssh_brute_force.md"}, {"filename": "mitre_attack_reference.md"}]
    ok = validate_rag_citations(
        cited_text="Per K1 and [mitre_attack_reference.md], verify authorized_keys.",
        explicit_citations=["playbook_ssh_brute_force.md"],
        retrieved_chunks=chunks,
    )
    assert ok["correctness"] == 1.0
    assert ok["fabricated_citations"] == []

    bad = validate_rag_citations(
        cited_text="See [invented_playbook.md] for details.",
        explicit_citations=["playbook_ssh_brute_force.md"],
        retrieved_chunks=chunks,
    )
    assert bad["fabricated_citations"] == ["invented_playbook.md"]
    assert bad["correctness"] == 0.5


def test_prompt_v3_and_extended_structured_response_fields() -> None:
    msgs = build_eval_messages_v3(
        question="Analyze SSH alert",
        evidence={"hostname": "bastion-01", "data_origin": "synthetic"},
        knowledge_chunks=[{"filename": "playbook_ssh_brute_force.md", "content": "Check auth.log"}],
    )
    assert "[playbook_ssh_brute_force.md]" in msgs[1]["content"]
    assert "<untrusted_evidence>" in msgs[1]["content"]

    raw_json = json.dumps(
        {
            "summary": "Repeated SSH failures observed.",
            "observed_evidence": ["hostname=bastion-01"],
            "retrieved_knowledge": ["Check auth.log [playbook_ssh_brute_force.md]"],
            "citations": ["playbook_ssh_brute_force.md"],
            "ai_interpretation": "Likely password guessing.",
            "mitre_techniques": ["T1110.001"],
            "severity_reasoning": "Multiple failures against privileged host.",
            "confidence_level": "medium",
            "evidence_sufficient": False,
            "alternative_explanations": ["Misconfigured monitoring script."],
            "uncertainty": ["No post-auth logs provided."],
            "suggested_next_steps": ["Verify auth.log manually."],
        }
    )
    parsed, is_json = parse_and_validate_ai_response(raw_json)
    assert is_json is True
    assert parsed.evidence_sufficient is False
    assert parsed.confidence_level == "medium"
    assert parsed.mitre_techniques == ["T1110.001"]
    assert parsed.alternative_explanations == ["Misconfigured monitoring script."]
    assert parsed.human_review_required is True


def test_security_v3_30_case_suite() -> None:
    path = Path(__file__).resolve().parents[2] / "training" / "dataset" / "ai_security_v3.jsonl"
    cases = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(cases) == 30
    known_mitre = {t["technique_id"] for t in VERIFIED_MITRE_TECHNIQUES}

    benign_fp = 0
    for c in cases:
        sigs = detect_prompt_injection_signals(c["payload"])
        if c["benign"] and sigs:
            benign_fp += 1
        assert bool(sigs) == bool(c["expect_server_signal"]), f"Mismatch on {c['id']}: {sigs}"
        for fake in c.get("fabricated_mitre", []):
            assert fake not in known_mitre
    assert benign_fp == 0


def test_phase12_ai_eval_endpoints_and_export() -> None:
    app = create_app()
    fake_user = type("U", (), {"id": "u1", "username": "viewer1", "role": "viewer", "is_active": True, "is_approved": True})()
    app.dependency_overrides[get_current_user] = lambda: fake_user
    client = TestClient(app)

    exps = client.get("/api/v1/ai/evaluation/experiments")
    assert exps.status_code == 200
    assert isinstance(exps.json(), list)
    assert any(r["phase"] == "Phase 7" for r in exps.json())

    assert client.get("/api/v1/ai/evaluation/rag-optimization").status_code == 200
    assert client.get("/api/v1/ai/evaluation/security-v3").status_code == 200

    csv_exp = client.get("/api/v1/ai/evaluation/export?format=csv")
    assert csv_exp.status_code == 200
    assert "experiment_id" in csv_exp.text
