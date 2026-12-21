"""Persistent local ChromaDB vector store wrapper."""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class VectorStoreHealth:
    persist_dir: str
    collection_name: str
    available: bool
    status: str
    chunk_count: int
    message: str


@dataclass(frozen=True)
class VectorMatch:
    chunk_id: str
    document: str
    metadata: dict[str, Any]
    similarity: float


class ChromaVectorStore:
    """Manages persistent cosine-similarity embeddings in local ChromaDB."""

    def __init__(
        self,
        *,
        persist_dir: str = "./chroma_db",
        collection_name: str = "safe_with_me_kb",
    ) -> None:
        self.persist_dir = str(Path(persist_dir).resolve())
        self.collection_name = collection_name
        self._client = None
        self._collection = None
        self._lock = threading.Lock()

    def _ensure_collection(self):
        if self._collection is not None:
            return self._collection
        with self._lock:
            if self._collection is not None:
                return self._collection
            import chromadb

            Path(self.persist_dir).mkdir(parents=True, exist_ok=True)
            client = chromadb.PersistentClient(path=self.persist_dir)
            collection = client.get_or_create_collection(
                name=self.collection_name,
                metadata={"hnsw:space": "cosine"},
            )
            self._client = client
            self._collection = collection
            return collection

    def upsert_chunks(
        self,
        *,
        ids: list[str],
        embeddings: list[list[float]],
        documents: list[str],
        metadatas: list[dict[str, Any]],
    ) -> None:
        if not ids:
            return
        collection = self._ensure_collection()
        collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas,
        )

    def delete_by_document_id(self, document_id: str) -> None:
        collection = self._ensure_collection()
        collection.delete(where={"document_id": document_id})

    def query(
        self,
        *,
        query_embedding: list[float],
        top_k: int = 5,
        where: dict[str, Any] | None = None,
    ) -> list[VectorMatch]:
        collection = self._ensure_collection()
        total = collection.count()
        if total == 0:
            return []
        n_results = min(max(1, top_k), total)
        kwargs: dict[str, Any] = {
            "query_embeddings": [query_embedding],
            "n_results": n_results,
            "include": ["documents", "metadatas", "distances"],
        }
        if where:
            kwargs["where"] = where
        raw = collection.query(**kwargs)
        ids = (raw.get("ids") or [[]])[0]
        docs = (raw.get("documents") or [[]])[0]
        metas = (raw.get("metadatas") or [[]])[0]
        dists = (raw.get("distances") or [[]])[0]

        matches: list[VectorMatch] = []
        for cid, doc, meta, dist in zip(ids, docs, metas, dists, strict=False):
            # Chroma cosine distance = 1 - cosine_similarity -> similarity in [0, 1].
            sim = max(0.0, min(1.0, 1.0 - float(dist)))
            matches.append(
                VectorMatch(
                    chunk_id=str(cid),
                    document=str(doc or ""),
                    metadata=dict(meta or {}),
                    similarity=round(sim, 4),
                )
            )
        return matches

    def count(self) -> int:
        return int(self._ensure_collection().count())

    def health(self) -> VectorStoreHealth:
        try:
            count = self.count()
            return VectorStoreHealth(
                persist_dir=self.persist_dir,
                collection_name=self.collection_name,
                available=True,
                status="ready",
                chunk_count=count,
                message=f"ChromaDB persistent collection '{self.collection_name}' ready ({count} vectors).",
            )
        except ImportError:
            return VectorStoreHealth(
                persist_dir=self.persist_dir,
                collection_name=self.collection_name,
                available=False,
                status="missing_dependency",
                chunk_count=0,
                message="Install 'chromadb' to enable persistent vector storage.",
            )
        except Exception as exc:  # noqa: BLE001
            return VectorStoreHealth(
                persist_dir=self.persist_dir,
                collection_name=self.collection_name,
                available=False,
                status="error",
                chunk_count=0,
                message=f"ChromaDB error ({exc.__class__.__name__}): {exc}",
            )


_STORE_INSTANCE: ChromaVectorStore | None = None
_STORE_LOCK = threading.Lock()


def get_vector_store(settings: Settings | None = None) -> ChromaVectorStore:
    global _STORE_INSTANCE
    cfg = settings or get_settings()
    with _STORE_LOCK:
        if (
            _STORE_INSTANCE is None
            or _STORE_INSTANCE.collection_name != cfg.chroma_collection_name
        ):
            _STORE_INSTANCE = ChromaVectorStore(
                persist_dir=cfg.chroma_persist_dir,
                collection_name=cfg.chroma_collection_name,
            )
        return _STORE_INSTANCE
