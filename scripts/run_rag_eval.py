#!/usr/bin/env python3
r"""
SAFE_WITH_ME — Reproducible RAG Evaluation Runner.

Seeds the bundled defensive knowledge base into an isolated in-memory SQLite DB
(so live PostgreSQL data is never modified) or the configured database, runs
retrieval evaluation (Precision@K, Hit Rate, MRR, Context Keyword Coverage), and
optionally runs real Ollama `qwen2.5:1.5b` grounded generation evaluation.

Usage:
    backend\.venv\Scripts\python.exe scripts/run_rag_eval.py --mode keyword --top-k 3
    backend\.venv\Scripts\python.exe scripts/run_rag_eval.py --mode hybrid --with-llm
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

def main() -> int:
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session, sessionmaker

    import app.models  # noqa: F401
    from app.core.config import Settings
    from app.database.base import Base
    from app.rag.evaluator import run_rag_evaluation
    from app.rag.service import RAGService
    from app.services.ai.ai_service import AIService

    parser = argparse.ArgumentParser(description="Run SAFE_WITH_ME RAG evaluation.")
    parser.add_argument("--mode", choices=["hybrid", "semantic", "keyword"], default="keyword")
    parser.add_argument("--top-k", type=int, default=3)
    parser.add_argument("--with-llm", action="store_true", help="Also run real Ollama generation.")
    parser.add_argument(
        "--output",
        type=Path,
        default=REPO_ROOT / "docs" / "rag_eval_results.json",
    )
    args = parser.parse_args()

    import tempfile

    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, class_=Session)

    tmp_chroma = tempfile.mkdtemp(prefix="safe_with_me_eval_chroma_")
    cfg = Settings(
        _env_file=None,
        ai_enabled=args.with_llm,
        rag_enabled=True,
        base_model_name="qwen2.5:1.5b",
        chroma_persist_dir=tmp_chroma,
        chroma_collection_name="safe_with_me_eval_kb",
    )
    rag_svc = RAGService(settings=cfg)

    with SessionLocal() as db:
        import hashlib

        from app.detection.engine import seed_default_rules
        from app.models.detection import DetectionRule, MitreTechnique
        from app.models.rag import KnowledgeChunk, KnowledgeDocument
        from app.rag.chunker import chunk_segments
        from app.rag.document_parser import extract_segments

        seed_default_rules(db)
        vector_ok = rag_svc.vector_store.health().available and rag_svc.embeddings.health().available

        if vector_ok and args.mode in {"hybrid", "semantic"}:
            seed_res = rag_svc.seed_default_knowledge_base(db, repo_root=REPO_ROOT)
            print(f"[seed] vector mode: {seed_res}")
        else:
            # Index text chunks directly into SQLite for real BM25 keyword evaluation
            # when ChromaDB is not yet installed in the environment.
            sources: list[tuple[str, bytes, str, str]] = []
            for path in sorted((REPO_ROOT / "knowledge-base").glob("*.md")):
                sources.append((path.name, path.read_bytes(), "cyber_playbook", f"knowledge-base/{path.name}"))
            for fname in ("EGAP_RISK_SCORING.md", "AI_ARCHITECTURE.md", "PHASE2_EVENT_COLLECTION.md"):
                p = REPO_ROOT / "docs" / fname
                if p.exists():
                    sources.append((fname, p.read_bytes(), "project_docs", f"docs/{fname}"))

            rules = db.query(DetectionRule).order_by(DetectionRule.rule_key).all()
            rlines = ["# SAFE_WITH_ME Detection Rules Catalog", ""]
            for r in rules:
                rlines.extend([f"## {r.rule_key} — {r.name}", f"MITRE: {', '.join(r.mitre_technique_ids or [])}", r.description, r.false_positive_notes, ""])
            sources.append(("safe_with_me_detection_rules.md", "\n".join(rlines).encode("utf-8"), "detection_rule", "db://detection_rules"))

            techs = db.query(MitreTechnique).order_by(MitreTechnique.technique_id).all()
            tlines = ["# SAFE_WITH_ME MITRE ATT&CK Mapped Techniques", ""]
            for t in techs:
                tlines.extend([f"## {t.technique_id} — {t.name} ({t.tactic})", t.description, ""])
            sources.append(("safe_with_me_mitre_mappings.md", "\n".join(tlines).encode("utf-8"), "mitre_attack", "https://attack.mitre.org/"))

            total_chunks = 0
            for fname, data, stype, sref in sources:
                segs = extract_segments("markdown", data)
                drafts = chunk_segments(segs, chunk_size=cfg.rag_chunk_size, chunk_overlap=cfg.rag_chunk_overlap)
                doc = KnowledgeDocument(
                    filename=fname,
                    title=fname.replace("_", " ").replace(".md", "").title(),
                    source_type=stype,
                    source_reference=sref,
                    file_format="markdown",
                    file_size_bytes=len(data),
                    content_hash=hashlib.sha256(data).hexdigest(),
                    status="indexed",
                    chunk_count=len(drafts),
                )
                db.add(doc)
                db.flush()
                for d in drafts:
                    db.add(
                        KnowledgeChunk(
                            id=f"{doc.id}:{d.chunk_index}",
                            document_id=doc.id,
                            chunk_index=d.chunk_index,
                            content=d.content,
                            page_number=d.page_number,
                            section=d.section,
                            chunk_metadata={"filename": fname, "source_type": stype},
                        )
                    )
                    total_chunks += 1
            db.commit()
            print(f"[seed] keyword-eval mode: docs={len(sources)} chunks={total_chunks} (vector_store_available={vector_ok})")

        ai_svc = AIService(settings=cfg) if args.with_llm else None
        eval_mode = args.mode if vector_ok else "keyword"
        report = run_rag_evaluation(
            db,
            rag_service=rag_svc,
            ai_service=ai_svc,
            mode=eval_mode,
            top_k=args.top_k,
            run_generation=args.with_llm,
            output_path=args.output,
        )
        print(json.dumps(report["metrics"], indent=2))
        print(f"Vector store chunks indexed: {rag_svc.vector_store.health().chunk_count}")
        print(f"Evaluation mode executed: {report['mode']}")
        print(f"Saved detailed evaluation report to: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
