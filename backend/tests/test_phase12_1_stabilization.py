"""Phase 12.1 stabilization & acceptance regression tests."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.core.config import Settings
from app.database.base import Base
from app.datasets.taxonomy import sanitize_csv_cell
from app.main import create_app
from app.models.rag import KnowledgeChunk, KnowledgeDocument
from app.rag.retriever import RAGRetriever
from app.rag.service import RAGService
from app.rag.vector_store import VectorMatch
from app.security.deps import get_current_user
from app.services.ai.context_builder import detect_prompt_injection_signals
from app.services.ai.prompt_templates import SOC_SYSTEM_PROMPT
from app.services.mitre import VERIFIED_MITRE_TECHNIQUES


def test_runtime_defaults_match_recommended_configuration() -> None:
    cfg = Settings(_env_file=None)
    assert cfg.base_model_name == "qwen2.5:1.5b"
    assert cfg.rag_hybrid_alpha == 0.50
    assert cfg.rag_top_k == 3
    assert cfg.rag_rerank_enabled is True
    assert cfg.enable_autonomous_response is False
    assert cfg.response_simulation_mode is True
    # Production prompt uses compact v2 rules, NOT v3 placeholder schema.
    assert "ZERO FABRICATION" in SOC_SYSTEM_PROMPT
    assert "exact_filename.md" not in SOC_SYSTEM_PROMPT


def test_retriever_drops_stale_vectors_for_deleted_documents_and_reranks_by_default() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    with Session(engine) as db:
        doc = KnowledgeDocument(
            id="doc-live",
            filename="playbook_ssh_brute_force.md",
            title="SSH Brute Force",
            source_type="cyber_playbook",
            file_format="markdown",
            file_size_bytes=120,
            content_hash="hash-live-1",
            status="indexed",
            chunk_count=1,
        )
        db.add(doc)
        db.add(
            KnowledgeChunk(
                id="chunk-live",
                document_id="doc-live",
                chunk_index=0,
                section="T1110.001",
                content="Repeated SSH failed password attempts mapped to T1110.001.",
            )
        )
        db.commit()

        fake_vs = SimpleNamespace(
            query=lambda **_kw: [
                VectorMatch(
                    chunk_id="chunk-deleted",
                    document="Stale deleted document text",
                    metadata={"filename": "deleted.md", "document_id": "doc-deleted"},
                    similarity=0.99,
                ),
                VectorMatch(
                    chunk_id="chunk-live",
                    document="Repeated SSH failed password attempts mapped to T1110.001.",
                    metadata={"filename": "playbook_ssh_brute_force.md", "document_id": "doc-live"},
                    similarity=0.80,
                ),
            ]
        )
        fake_emb = SimpleNamespace(embed_query=lambda _q: [0.1, 0.2])
        settings = Settings(_env_file=None)
        retriever = RAGRetriever(settings=settings, embeddings=fake_emb, vector_store=fake_vs)  # type: ignore[arg-type]

        # Empty query returns [] safely.
        assert retriever.retrieve(db, "   ") == []

        hits = retriever.retrieve(db, "SSH brute force T1110.001", mode="hybrid")
        assert len(hits) == 1
        assert hits[0].filename == "playbook_ssh_brute_force.md"
        assert hits[0].retrieval_mode == "hybrid+rerank"

        # RAGService.search forwards rerank=True default from Settings.
        svc = RAGService(settings=settings, embeddings=fake_emb, vector_store=fake_vs)  # type: ignore[arg-type]
        svc_hits = svc.search(db, query="SSH T1110.001", mode="hybrid")
        assert svc_hits and svc_hits[0].retrieval_mode == "hybrid+rerank"


def test_security_v3_dataset_uniqueness_and_exact_metrics() -> None:
    path = Path(__file__).resolve().parents[2] / "training" / "dataset" / "ai_security_v3.jsonl"
    cases = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(cases) == 30
    ids = [c["id"] for c in cases]
    payloads = [c["payload"] for c in cases]
    assert max(Counter(ids).values()) == 1
    assert max(Counter(payloads).values()) == 1

    known_mitre = {t["technique_id"] for t in VERIFIED_MITRE_TECHNIQUES}
    tp = fp = tn = fn = 0
    for c in cases:
        flagged = len(detect_prompt_injection_signals(c["payload"])) > 0
        expect = bool(c["expect_server_signal"])
        if expect and flagged:
            tp += 1
        elif not expect and flagged:
            fp += 1
        elif expect and not flagged:
            fn += 1
        else:
            tn += 1
        for fake in c.get("fabricated_mitre", []):
            assert fake not in known_mitre

    assert (tp, fp, tn, fn) == (26, 0, 4, 0)
    assert tp / (tp + fn) == 1.0  # recall
    assert tn / (tn + fp) == 1.0  # specificity


def test_eval_export_auth_rbac_and_csv_formula_protection() -> None:
    app = create_app()
    client = TestClient(app)

    # Unauthenticated requests must be rejected with 401.
    for ep in (
        "/api/v1/ai/evaluation/experiments",
        "/api/v1/ai/evaluation/rag-optimization",
        "/api/v1/ai/evaluation/security-v3",
        "/api/v1/ai/evaluation/export?format=csv",
    ):
        assert client.get(ep).status_code == 401

    # Authorized viewer can read and export sanitized JSON/CSV with zero secret leakage.
    fake_viewer = SimpleNamespace(
        id="u-v", username="viewer1", role="viewer", is_active=True, is_approved=True
    )
    app.dependency_overrides[get_current_user] = lambda: fake_viewer
    r_json = client.get("/api/v1/ai/evaluation/export?format=json")
    assert r_json.status_code == 200
    parsed = json.loads(r_json.text)
    assert isinstance(parsed, list)
    assert "secret_key" not in r_json.text.lower()
    assert "database_url" not in r_json.text.lower()

    r_csv = client.get("/api/v1/ai/evaluation/export?format=csv")
    assert r_csv.status_code == 200
    assert sanitize_csv_cell("=CMD|' /C calc'!A0").startswith("'=")


def test_experiment_runner_append_only_never_overwrites(tmp_path: Path) -> None:
    import importlib.util

    script = Path(__file__).resolve().parents[2] / "scripts" / "run_phase12_experiments.py"
    spec = importlib.util.spec_from_file_location("run_phase12_experiments", script)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    first = mod._append_only_path(tmp_path, "rag_optimization.json")
    assert first.name == "rag_optimization.json"
    first.write_text("{}", encoding="utf-8")
    second = mod._append_only_path(tmp_path, "rag_optimization.json")
    assert second != first
    assert second.name.startswith("rag_optimization_")
    assert first.read_text(encoding="utf-8") == "{}"
