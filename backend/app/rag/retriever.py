"""Semantic and Hybrid (vector + lexical BM25-style) retriever for SAFE_WITH_ME RAG."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.rag import KnowledgeChunk, KnowledgeDocument
from app.rag.embeddings import EmbeddingProvider, get_embedding_provider
from app.rag.vector_store import ChromaVectorStore, get_vector_store

_TOKEN_RE = re.compile(r"[a-z0-9_.\-]{2,}")
_STOPWORDS = frozenset(
    {
        "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
        "what", "how", "why", "when", "where", "which", "who", "into", "about",
        "have", "has", "had", "does", "did", "can", "could", "should", "would",
        "not", "but", "you", "your", "our", "all", "any", "its", "their", "them",
    }
)


def tokenize(text: str) -> list[str]:
    return [t for t in _TOKEN_RE.findall(text.lower()) if t not in _STOPWORDS]


def normalize_query(query: str) -> str:
    """Normalize control chars, whitespace, and punctuation noise before retrieval."""
    cleaned = re.sub(r"[\x00-\x1f\x7f]+", " ", query or "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _rerank_chunks(query: str, chunks: list[RetrievedChunk]) -> list[RetrievedChunk]:
    """Deterministic lightweight reranker boosting exact query-term, MITRE ID, and title/section hits."""
    q_tokens = set(tokenize(query))
    q_mitre = set(re.findall(r"\bt\d{4}(?:\.\d{3})?\b", query.lower()))
    if not q_tokens and not q_mitre:
        return chunks

    reranked: list[tuple[float, RetrievedChunk]] = []
    for ch in chunks:
        title_sec_tokens = set(tokenize(f"{ch.title} {ch.section or ''} {ch.filename}"))
        body_tokens = set(tokenize(ch.content))
        cov_body = len(q_tokens & body_tokens) / max(len(q_tokens), 1)
        cov_head = len(q_tokens & title_sec_tokens) / max(len(q_tokens), 1)
        mitre_text = f"{ch.title} {ch.section or ''} {ch.content}".lower()
        mitre_bonus = 0.25 if (q_mitre and any(m in mitre_text for m in q_mitre)) else 0.0
        # Combine base retrieval score (60%) + body coverage (20%) + header coverage (20%) + MITRE exact bonus.
        final_score = round(
            min(1.0, 0.60 * ch.score + 0.20 * cov_body + 0.20 * cov_head + mitre_bonus),
            4,
        )
        reranked.append(
            (
                final_score,
                RetrievedChunk(
                    chunk_id=ch.chunk_id,
                    document_id=ch.document_id,
                    filename=ch.filename,
                    title=ch.title,
                    source_type=ch.source_type,
                    source_reference=ch.source_reference,
                    page_number=ch.page_number,
                    section=ch.section,
                    chunk_index=ch.chunk_index,
                    content=ch.content,
                    score=final_score,
                    vector_score=ch.vector_score,
                    keyword_score=ch.keyword_score,
                    retrieval_mode=f"{ch.retrieval_mode}+rerank",
                ),
            )
        )
    reranked.sort(key=lambda pair: pair[0], reverse=True)
    return [pair[1] for pair in reranked]


@dataclass(frozen=True)
class RetrievedChunk:
    chunk_id: str
    document_id: str
    filename: str
    title: str
    source_type: str
    source_reference: str | None
    page_number: int | None
    section: str | None
    chunk_index: int
    content: str
    score: float
    vector_score: float | None
    keyword_score: float | None
    retrieval_mode: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "chunk_id": self.chunk_id,
            "document_id": self.document_id,
            "filename": self.filename,
            "title": self.title,
            "source_type": self.source_type,
            "source_reference": self.source_reference,
            "page_number": self.page_number,
            "section": self.section,
            "chunk_index": self.chunk_index,
            "content": self.content,
            "score": self.score,
            "vector_score": self.vector_score,
            "keyword_score": self.keyword_score,
            "retrieval_mode": self.retrieval_mode,
        }


def _keyword_search(
    db: Session,
    query: str,
    *,
    source_type: str | None = None,
    document_id: str | None = None,
) -> dict[str, tuple[KnowledgeChunk, KnowledgeDocument, float]]:
    """Lightweight BM25-inspired lexical scorer over indexed PostgreSQL chunks."""
    q_tokens = tokenize(query)
    if not q_tokens:
        return {}

    stmt = (
        select(KnowledgeChunk, KnowledgeDocument)
        .join(KnowledgeDocument, KnowledgeChunk.document_id == KnowledgeDocument.id)
        .where(KnowledgeDocument.status == "indexed")
    )
    if source_type:
        stmt = stmt.where(KnowledgeDocument.source_type == source_type)
    if document_id:
        stmt = stmt.where(KnowledgeDocument.id == document_id)

    rows = db.execute(stmt).all()
    if not rows:
        return {}

    doc_count = len(rows)
    df: Counter[str] = Counter()
    tokenized_docs: list[tuple[KnowledgeChunk, KnowledgeDocument, Counter[str], int]] = []
    for chunk, doc in rows:
        tokens = tokenize(f"{doc.title} {chunk.section or ''} {chunk.content}")
        counts = Counter(tokens)
        tokenized_docs.append((chunk, doc, counts, max(len(tokens), 1)))
        for t in set(q_tokens):
            if t in counts:
                df[t] += 1

    avg_len = sum(d[3] for d in tokenized_docs) / doc_count
    k1, b = 1.2, 0.75
    raw_scores: dict[str, tuple[KnowledgeChunk, KnowledgeDocument, float]] = {}
    max_score = 0.0

    for chunk, doc, counts, length in tokenized_docs:
        score = 0.0
        for term in set(q_tokens):
            tf = counts.get(term, 0)
            if tf == 0:
                continue
            idf = math.log(1.0 + (doc_count - df[term] + 0.5) / (df[term] + 0.5))
            denom = tf + k1 * (1.0 - b + b * (length / avg_len))
            score += idf * ((tf * (k1 + 1.0)) / denom)
        if score > 0:
            raw_scores[chunk.id] = (chunk, doc, score)
            if score > max_score:
                max_score = score

    if max_score <= 0:
        return {}
    # Normalize lexical scores to [0, 1] so they combine cleanly with cosine similarity.
    return {
        cid: (chunk, doc, round(score / max_score, 4))
        for cid, (chunk, doc, score) in raw_scores.items()
    }


class RAGRetriever:
    """Performs semantic (vector) or hybrid (vector + keyword) retrieval with citations."""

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

    def retrieve(
        self,
        db: Session,
        query: str,
        *,
        mode: str = "hybrid",
        top_k: int | None = None,
        min_score: float | None = None,
        source_type: str | None = None,
        document_id: str | None = None,
        alpha: float | None = None,
        rerank: bool | None = None,
    ) -> list[RetrievedChunk]:
        cleaned_query = normalize_query(query)
        if not cleaned_query:
            return []

        k = top_k if top_k is not None else self.settings.rag_top_k
        threshold = min_score if min_score is not None else self.settings.rag_min_score
        weight_vec = alpha if alpha is not None else self.settings.rag_hybrid_alpha
        weight_vec = max(0.0, min(1.0, weight_vec))
        use_rerank = self.settings.rag_rerank_enabled if rerank is None else rerank

        where_filter: dict[str, Any] | None = None
        clauses: list[dict[str, Any]] = []
        if source_type:
            clauses.append({"source_type": source_type})
        if document_id:
            clauses.append({"document_id": document_id})
        if len(clauses) == 1:
            where_filter = clauses[0]
        elif len(clauses) > 1:
            where_filter = {"$and": clauses}

        vec_scores: dict[str, float] = {}
        vec_meta: dict[str, dict[str, Any]] = {}
        vec_docs: dict[str, str] = {}
        vector_available = True

        if mode in {"semantic", "hybrid"}:
            try:
                q_emb = self.embeddings.embed_query(cleaned_query)
                vec_matches = self.vector_store.query(
                    query_embedding=q_emb,
                    top_k=max(k * 3, 10),
                    where=where_filter,
                )
                for m in vec_matches:
                    vec_scores[m.chunk_id] = m.similarity
                    vec_meta[m.chunk_id] = m.metadata
                    vec_docs[m.chunk_id] = m.document
            except Exception:  # noqa: BLE001
                vector_available = False

        kw_hits = (
            _keyword_search(
                db,
                cleaned_query,
                source_type=source_type,
                document_id=document_id,
            )
            if mode in {"hybrid", "keyword"} or not vector_available
            else {}
        )

        candidate_ids = list(dict.fromkeys(list(vec_scores.keys()) + list(kw_hits.keys())))
        if not candidate_ids:
            return []

        # Load authoritative metadata from PostgreSQL to preserve provenance & avoid stale deletes.
        db_rows = db.execute(
            select(KnowledgeChunk, KnowledgeDocument)
            .join(KnowledgeDocument, KnowledgeChunk.document_id == KnowledgeDocument.id)
            .where(
                KnowledgeChunk.id.in_(candidate_ids),
                KnowledgeDocument.status == "indexed",
            )
        ).all()
        db_map = {chunk.id: (chunk, doc) for chunk, doc in db_rows}

        scored: list[RetrievedChunk] = []
        seen_content_fps: set[str] = set()

        for cid in candidate_ids:
            v_score = vec_scores.get(cid)
            k_tuple = kw_hits.get(cid)
            k_score = k_tuple[2] if k_tuple else None

            if mode == "semantic" and vector_available:
                combined = v_score or 0.0
            elif mode == "keyword" or not vector_available:
                combined = k_score or 0.0
            else:
                combined = weight_vec * (v_score or 0.0) + (1.0 - weight_vec) * (k_score or 0.0)
            combined = round(combined, 4)

            if combined < threshold:
                continue

            if cid in db_map:
                chunk, doc = db_map[cid]
                content = chunk.content
                meta_doc_id = doc.id
                filename = doc.filename
                title = doc.title
                src_type = doc.source_type
                src_ref = doc.source_reference
                page_no = chunk.page_number
                section = chunk.section
                chunk_idx = chunk.chunk_index
            else:
                # Never return stale vector hits for deleted or non-indexed documents.
                continue

            # Deduplicate near-identical chunk text.
            fp = re.sub(r"\s+", " ", content.lower())[:220]
            if fp in seen_content_fps:
                continue
            seen_content_fps.add(fp)

            actual_mode = "keyword_fallback" if (mode != "keyword" and not vector_available) else mode
            scored.append(
                RetrievedChunk(
                    chunk_id=cid,
                    document_id=meta_doc_id,
                    filename=filename,
                    title=title,
                    source_type=src_type,
                    source_reference=src_ref,
                    page_number=page_no,
                    section=section,
                    chunk_index=chunk_idx,
                    content=content,
                    score=combined,
                    vector_score=v_score,
                    keyword_score=k_score,
                    retrieval_mode=actual_mode,
                )
            )

        scored.sort(key=lambda r: r.score, reverse=True)
        pool = scored[: max(1, k * 3)] if use_rerank else scored[: max(1, k)]
        if use_rerank:
            return _rerank_chunks(cleaned_query, pool)[: max(1, k)]
        return pool
