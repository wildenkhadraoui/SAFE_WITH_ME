"""High-level RAG ingestion, knowledge base seeding, deletion, and stats service."""

from __future__ import annotations

import hashlib
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.detection.engine import seed_default_rules
from app.models.detection import DetectionRule, MitreTechnique
from app.models.foundation import AuditLog
from app.models.rag import KnowledgeChunk, KnowledgeDocument
from app.rag.chunker import chunk_segments
from app.rag.document_parser import extract_segments, validate_upload
from app.rag.embeddings import EmbeddingProvider, get_embedding_provider
from app.rag.retriever import RAGRetriever, RetrievedChunk
from app.rag.vector_store import ChromaVectorStore, get_vector_store

logger = logging.getLogger(__name__)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class RAGService:
    """Coordinates document ingestion, ChromaDB indexing, deletion, and hybrid retrieval."""

    def __init__(
        self,
        *,
        settings: Settings | None = None,
        embeddings: EmbeddingProvider | None = None,
        vector_store: ChromaVectorStore | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.embeddings = embeddings or get_embedding_provider(self.settings)
        self.vector_store = vector_store or get_vector_store(self.settings)
        self.retriever = RAGRetriever(
            settings=self.settings,
            embeddings=self.embeddings,
            vector_store=self.vector_store,
        )

    def get_health(self, db: Session) -> dict[str, Any]:
        emb_health = self.embeddings.health()
        vs_health = self.vector_store.health()
        doc_count = int(db.scalar(select(func.count(KnowledgeDocument.id))) or 0)
        chunk_count = int(db.scalar(select(func.count(KnowledgeChunk.id))) or 0)

        if not self.settings.rag_enabled:
            overall = "disabled"
        elif emb_health.available and vs_health.available:
            overall = "ready"
        else:
            overall = "degraded"

        return {
            "rag_enabled": self.settings.rag_enabled,
            "status": overall,
            "embedding": {
                "model_name": emb_health.model_name,
                "device": emb_health.device,
                "loaded": emb_health.loaded,
                "available": emb_health.available,
                "dimension": emb_health.dimension,
                "status": emb_health.status,
                "message": emb_health.message,
            },
            "vector_store": {
                "persist_dir": vs_health.persist_dir,
                "collection_name": vs_health.collection_name,
                "available": vs_health.available,
                "status": vs_health.status,
                "chunk_count": vs_health.chunk_count,
                "message": vs_health.message,
            },
            "database_documents": doc_count,
            "database_chunks": chunk_count,
            "config": {
                "chunk_size": self.settings.rag_chunk_size,
                "chunk_overlap": self.settings.rag_chunk_overlap,
                "top_k": self.settings.rag_top_k,
                "min_score": self.settings.rag_min_score,
                "hybrid_alpha": self.settings.rag_hybrid_alpha,
                "max_upload_mb": self.settings.rag_max_upload_mb,
            },
        }

    def ingest_bytes(
        self,
        db: Session,
        *,
        filename: str,
        data: bytes,
        title: str | None = None,
        source_type: str = "uploaded_document",
        source_reference: str | None = None,
        overwrite_if_exists: bool = False,
        actor: str = "rag_ingestor",
    ) -> dict[str, Any]:
        safe_name, file_format = validate_upload(
            filename, len(data), self.settings.rag_max_upload_mb
        )
        content_hash = _sha256_bytes(data)

        existing = db.scalar(
            select(KnowledgeDocument).where(KnowledgeDocument.content_hash == content_hash)
        )
        if existing is not None and not overwrite_if_exists:
            return {
                "status": "duplicate",
                "duplicate": True,
                "document": existing,
                "message": f"Identical document already indexed as '{existing.filename}' (id={existing.id}).",
            }
        if existing is not None and overwrite_if_exists:
            self.delete_document(db, existing.id, actor=actor)

        doc_title = (title or Path(safe_name).stem.replace("_", " ").replace("-", " ").title()).strip()
        doc = KnowledgeDocument(
            filename=safe_name,
            title=doc_title[:255],
            source_type=source_type.strip().lower()[:64],
            source_reference=source_reference[:512] if source_reference else None,
            file_format=file_format,
            file_size_bytes=len(data),
            content_hash=content_hash,
            status="processing",
            chunk_count=0,
            doc_metadata={
                "chunk_size": self.settings.rag_chunk_size,
                "chunk_overlap": self.settings.rag_chunk_overlap,
            },
        )
        db.add(doc)
        db.flush()

        try:
            segments = extract_segments(file_format, data)
            drafts = chunk_segments(
                segments,
                chunk_size=self.settings.rag_chunk_size,
                chunk_overlap=self.settings.rag_chunk_overlap,
            )
            now_iso = datetime.now(UTC).isoformat()
            chunk_ids = [f"{doc.id}:{d.chunk_index}" for d in drafts]
            texts = [d.content for d in drafts]
            embeddings = self.embeddings.embed_documents(texts)

            metadatas: list[dict[str, Any]] = []
            for d in drafts:
                meta: dict[str, Any] = {
                    "document_id": doc.id,
                    "filename": doc.filename,
                    "title": doc.title,
                    "source_type": doc.source_type,
                    "chunk_index": d.chunk_index,
                    "ingested_at": now_iso,
                }
                if doc.source_reference:
                    meta["source_reference"] = doc.source_reference
                if d.page_number is not None:
                    meta["page_number"] = d.page_number
                if d.section:
                    meta["section"] = d.section
                metadatas.append(meta)

            self.vector_store.upsert_chunks(
                ids=chunk_ids,
                embeddings=embeddings,
                documents=texts,
                metadatas=metadatas,
            )

            for cid, d, meta in zip(chunk_ids, drafts, metadatas, strict=True):
                db.add(
                    KnowledgeChunk(
                        id=cid,
                        document_id=doc.id,
                        chunk_index=d.chunk_index,
                        content=d.content,
                        page_number=d.page_number,
                        section=d.section,
                        chunk_metadata=meta,
                    )
                )

            doc.status = "indexed"
            doc.chunk_count = len(drafts)
            doc.error_message = None

            db.add(
                AuditLog(
                    actor=actor,
                    action="rag.ingest",
                    resource_type="knowledge_document",
                    resource_id=doc.id,
                    outcome="success",
                    details=f"file={doc.filename} format={file_format} chunks={len(drafts)} source={doc.source_type}",
                )
            )
            db.commit()
            db.refresh(doc)
            return {
                "status": "indexed",
                "duplicate": False,
                "document": doc,
                "message": f"Indexed '{doc.filename}' into {len(drafts)} chunk(s).",
            }
        except Exception as exc:  # noqa: BLE001
            doc.status = "failed"
            doc.error_message = f"{exc.__class__.__name__}: {exc}"
            db.add(
                AuditLog(
                    actor=actor,
                    action="rag.ingest",
                    resource_type="knowledge_document",
                    resource_id=doc.id,
                    outcome="error",
                    details=f"file={doc.filename} error={doc.error_message}",
                )
            )
            db.commit()
            db.refresh(doc)
            logger.exception("Document ingestion failed for %s", doc.filename)
            raise

    def delete_document(self, db: Session, document_id: str, *, actor: str = "rag_admin") -> bool:
        doc = db.scalar(select(KnowledgeDocument).where(KnowledgeDocument.id == document_id))
        if doc is None:
            return False
        try:
            self.vector_store.delete_by_document_id(document_id)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed deleting vectors for %s: %s", document_id, exc)
        filename = doc.filename
        db.delete(doc)
        db.add(
            AuditLog(
                actor=actor,
                action="rag.delete",
                resource_type="knowledge_document",
                resource_id=document_id,
                outcome="success",
                details=f"file={filename}",
            )
        )
        db.commit()
        return True

    def search(
        self,
        db: Session,
        *,
        query: str,
        mode: str = "hybrid",
        top_k: int | None = None,
        min_score: float | None = None,
        source_type: str | None = None,
        document_id: str | None = None,
        rerank: bool | None = None,
    ) -> list[RetrievedChunk]:
        use_rerank = self.settings.rag_rerank_enabled if rerank is None else rerank
        return self.retriever.retrieve(
            db,
            query,
            mode=mode,
            top_k=top_k,
            min_score=min_score,
            source_type=source_type,
            document_id=document_id,
            rerank=use_rerank,
        )

    def get_stats(self, db: Session) -> dict[str, Any]:
        total_docs = int(db.scalar(select(func.count(KnowledgeDocument.id))) or 0)
        total_chunks = int(db.scalar(select(func.count(KnowledgeChunk.id))) or 0)
        by_status = {
            str(k): int(v)
            for k, v in db.execute(
                select(KnowledgeDocument.status, func.count(KnowledgeDocument.id)).group_by(
                    KnowledgeDocument.status
                )
            ).all()
        }
        by_source = {
            str(k): int(v)
            for k, v in db.execute(
                select(KnowledgeDocument.source_type, func.count(KnowledgeDocument.id)).group_by(
                    KnowledgeDocument.source_type
                )
            ).all()
        }
        recent = db.scalars(
            select(KnowledgeDocument).order_by(desc(KnowledgeDocument.ingested_at)).limit(8)
        ).all()
        return {
            "total_documents": total_docs,
            "total_chunks": total_chunks,
            "by_status": by_status,
            "by_source_type": by_source,
            "recent_documents": [
                {
                    "id": d.id,
                    "filename": d.filename,
                    "title": d.title,
                    "source_type": d.source_type,
                    "status": d.status,
                    "chunk_count": d.chunk_count,
                    "ingested_at": d.ingested_at.isoformat(),
                }
                for d in recent
            ],
        }

    def seed_default_knowledge_base(
        self,
        db: Session,
        *,
        repo_root: Path | None = None,
    ) -> dict[str, Any]:
        """Controlled, idempotent ingestion of local playbooks, project docs, rules, and MITRE catalog."""
        root = repo_root or Path(__file__).resolve().parents[3]
        seed_default_rules(db)

        indexed = 0
        duplicates = 0
        errors: list[str] = []

        # 1. Local defensive playbooks in knowledge-base/
        kb_dir = root / "knowledge-base"
        if kb_dir.exists():
            for path in sorted(kb_dir.glob("*.md")):
                try:
                    res = self.ingest_bytes(
                        db,
                        filename=path.name,
                        data=path.read_bytes(),
                        source_type="cyber_playbook",
                        source_reference=f"knowledge-base/{path.name}",
                        actor="rag_seed",
                    )
                    if res["duplicate"]:
                        duplicates += 1
                    else:
                        indexed += 1
                except Exception as exc:  # noqa: BLE001
                    errors.append(f"{path.name}: {exc}")

        # 2. Key SAFE_WITH_ME project docs
        selected_docs = [
            ("EGAP_RISK_SCORING.md", "project_docs"),
            ("AI_ARCHITECTURE.md", "project_docs"),
            ("PHASE2_EVENT_COLLECTION.md", "project_docs"),
        ]
        docs_dir = root / "docs"
        for fname, src_type in selected_docs:
            path = docs_dir / fname
            if not path.exists():
                continue
            try:
                res = self.ingest_bytes(
                    db,
                    filename=fname,
                    data=path.read_bytes(),
                    source_type=src_type,
                    source_reference=f"docs/{fname}",
                    actor="rag_seed",
                )
                if res["duplicate"]:
                    duplicates += 1
                else:
                    indexed += 1
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{fname}: {exc}")

        # 3. Export current DB Detection Rules as structured markdown reference
        rules = list(db.scalars(select(DetectionRule).order_by(DetectionRule.rule_key)).all())
        if rules:
            lines = ["# SAFE_WITH_ME Detection Rules Catalog", ""]
            for r in rules:
                lines.extend(
                    [
                        f"## {r.rule_key} — {r.name}",
                        f"- Severity: {r.severity} | Category: {r.category} | Enabled: {r.enabled}",
                        f"- MITRE ATT&CK: {', '.join(r.mitre_technique_ids or []) or 'none'}",
                        f"- Required fields: {', '.join(r.required_fields or [])}",
                        f"- Description: {r.description}",
                        f"- False-positive considerations: {r.false_positive_notes}",
                        "",
                    ]
                )
            try:
                res = self.ingest_bytes(
                    db,
                    filename="safe_with_me_detection_rules.md",
                    data="\n".join(lines).encode("utf-8"),
                    title="SAFE_WITH_ME Detection Rules Catalog",
                    source_type="detection_rule",
                    source_reference="db://detection_rules",
                    actor="rag_seed",
                )
                if res["duplicate"]:
                    duplicates += 1
                else:
                    indexed += 1
            except Exception as exc:  # noqa: BLE001
                errors.append(f"detection_rules: {exc}")

        # 4. Export verified MITRE ATT&CK mappings catalog
        techniques = list(db.scalars(select(MitreTechnique).order_by(MitreTechnique.technique_id)).all())
        if techniques:
            lines = ["# SAFE_WITH_ME MITRE ATT&CK Mapped Techniques", ""]
            for t in techniques:
                lines.extend(
                    [
                        f"## {t.technique_id} — {t.name} ({t.tactic})",
                        f"- Reference URL: {t.url}",
                        f"- Description: {t.description}",
                        "",
                    ]
                )
            try:
                res = self.ingest_bytes(
                    db,
                    filename="safe_with_me_mitre_mappings.md",
                    data="\n".join(lines).encode("utf-8"),
                    title="SAFE_WITH_ME MITRE ATT&CK Mapped Techniques",
                    source_type="mitre_attack",
                    source_reference="https://attack.mitre.org/",
                    actor="rag_seed",
                )
                if res["duplicate"]:
                    duplicates += 1
                else:
                    indexed += 1
            except Exception as exc:  # noqa: BLE001
                errors.append(f"mitre_techniques: {exc}")

        return {
            "indexed": indexed,
            "duplicates_skipped": duplicates,
            "errors": errors,
        }
