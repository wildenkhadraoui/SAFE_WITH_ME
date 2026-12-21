"""Local CPU-safe embedding provider supporting SentenceTransformers and ONNX all-MiniLM-L6-v2."""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


class EmbeddingProvider(Protocol):
    model_name: str
    device: str

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...

    def health(self) -> EmbeddingHealth: ...


@dataclass(frozen=True)
class EmbeddingHealth:
    model_name: str
    device: str
    loaded: bool
    available: bool
    dimension: int | None
    status: str
    message: str


class _DirectONNXMiniLM:
    """
    Runs cached `all-MiniLM-L6-v2` ONNX strictly on CPU via `onnxruntime`.
    Compatible with both `tokenizers >= 1.0` (compile/Truncation/Padding API)
    and legacy `tokenizers < 1.0` (enable_truncation/enable_padding API), avoiding
    ChromaDB 1.5.9's `tokenizers 1.0.0` incompatibility.
    """

    def __init__(self, model_dir: Path, max_length: int = 256) -> None:
        import onnxruntime as ort
        from tokenizers import Tokenizer

        model_path = model_dir / "model.onnx"
        tok_path = model_dir / "tokenizer.json"
        if not model_path.exists() or not tok_path.exists():
            raise FileNotFoundError(
                f"Cached ONNX all-MiniLM-L6-v2 files not found under {model_dir}."
            )

        tok = Tokenizer.from_file(str(tok_path))
        if hasattr(tok, "enable_truncation"):
            tok.enable_truncation(max_length=max_length)
            tok.enable_padding(pad_id=0, pad_token="[PAD]", length=max_length)
            self._tokenizer = tok
        else:
            # tokenizers >= 1.0.0 API
            from tokenizers import Padding, Truncation

            tok.truncation = Truncation(max_length=max_length)
            tok.padding = Padding(pad_id=0, pad_token="[PAD]", length=max_length)
            self._tokenizer = tok.compile()

        so = ort.SessionOptions()
        so.log_severity_level = 3
        self._session = ort.InferenceSession(
            str(model_path),
            sess_options=so,
            providers=["CPUExecutionProvider"],
        )

    def encode(self, texts: list[str], batch_size: int = 32) -> list[list[float]]:
        import numpy as np

        vectors: list[list[float]] = []
        for i in range(0, len(texts), batch_size):
            batch = [t if t else " " for t in texts[i : i + batch_size]]
            encoded = self._tokenizer.encode_batch(batch)
            input_ids = np.array([e.ids for e in encoded], dtype=np.int64)
            attention_mask = np.array([e.attention_mask for e in encoded], dtype=np.int64)
            token_type_ids = np.zeros_like(input_ids, dtype=np.int64)

            last_hidden_state = self._session.run(
                None,
                {
                    "input_ids": input_ids,
                    "attention_mask": attention_mask,
                    "token_type_ids": token_type_ids,
                },
            )[0]

            mask_expanded = np.expand_dims(attention_mask, -1)
            summed = np.sum(last_hidden_state * mask_expanded, axis=1)
            denom = np.clip(mask_expanded.sum(axis=1), a_min=1e-9, a_max=None)
            pooled = summed / denom
            norms = np.clip(np.linalg.norm(pooled, axis=1, keepdims=True), a_min=1e-12, a_max=None)
            normalized = (pooled / norms).astype(np.float32)
            vectors.extend(normalized.tolist())
        return vectors


def _default_onnx_cache_dir() -> Path:
    return Path.home() / ".cache" / "chroma" / "onnx_models" / "all-MiniLM-L6-v2" / "onnx"


class LocalMiniLMProvider:
    """
    Lazy-loading local embedding provider running strictly on CPU by default so
    Ollama keeps all 6 GB GPU VRAM.

    Backend priority:
      1. Direct ONNX Runtime (`all-MiniLM-L6-v2`, 384-dim, CPUExecutionProvider)
         when the cached model files are present (handles tokenizers 1.x & 0.x).
      2. `sentence-transformers` if installed.
      3. ChromaDB's built-in `ONNXMiniLM_L6_V2` downloader fallback.
    """

    def __init__(
        self,
        *,
        model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
        device: str = "cpu",
    ) -> None:
        self.model_name = model_name
        self.device = device
        self._backend: str | None = None
        self._model: Any = None
        self._dimension: int | None = None
        self._last_error: str | None = None
        self._lock = threading.Lock()

    def _resolve_device(self) -> str:
        if self.device == "cpu":
            return "cpu"
        if self.device == "cuda":
            try:
                import torch

                if torch.cuda.is_available():
                    return "cuda"
            except ImportError:
                pass
            logger.warning("CUDA requested for embeddings but unavailable; falling back to CPU.")
            return "cpu"
        return "cpu"

    def _has_direct_onnx_cache(self) -> bool:
        d = _default_onnx_cache_dir()
        if not ((d / "model.onnx").exists() and (d / "tokenizer.json").exists()):
            return False
        try:
            import onnxruntime  # noqa: F401
            import tokenizers  # noqa: F401

            return True
        except ImportError:
            return False

    def _detect_backend(self) -> str | None:
        if self._has_direct_onnx_cache():
            return "direct_onnx_minilm"
        try:
            import sentence_transformers  # noqa: F401

            return "sentence_transformers"
        except ImportError:
            pass
        try:
            from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2  # noqa: F401

            return "chroma_onnx_minilm"
        except ImportError:
            return None

    def _ensure_loaded(self):
        if self._model is not None:
            return self._model, self._backend
        with self._lock:
            if self._model is not None:
                return self._model, self._backend
            backend = self._detect_backend()
            try:
                if backend == "direct_onnx_minilm":
                    logger.info("Loading local cached ONNX all-MiniLM-L6-v2 on CPUExecutionProvider")
                    model = _DirectONNXMiniLM(_default_onnx_cache_dir())
                    self.device = "cpu"
                    self._backend = "direct_onnx_minilm"
                    self._model = model
                    self._dimension = 384
                    self._last_error = None
                    return model, self._backend

                if backend == "sentence_transformers":
                    from sentence_transformers import SentenceTransformer

                    resolved = self._resolve_device()
                    logger.info("Loading SentenceTransformer %s on %s", self.model_name, resolved)
                    model = SentenceTransformer(self.model_name, device=resolved)
                    self.device = resolved
                    self._backend = "sentence_transformers"
                    self._model = model
                    self._dimension = int(model.get_sentence_embedding_dimension())
                    self._last_error = None
                    return model, self._backend

                if backend == "chroma_onnx_minilm":
                    from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

                    logger.info("Loading ChromaDB ONNXMiniLM_L6_V2 on CPU (zero-PyTorch)")
                    fn = ONNXMiniLM_L6_V2()
                    self.device = "cpu"
                    self._backend = "chroma_onnx_minilm"
                    self._model = fn
                    self._dimension = 384
                    self._last_error = None
                    return fn, self._backend

                raise RuntimeError(
                    "No local embedding runtime available (install 'chromadb' or 'sentence-transformers')."
                )
            except Exception as exc:  # noqa: BLE001
                self._last_error = f"{exc.__class__.__name__}: {exc}"
                logger.error("Failed to initialize embedding backend: %s", self._last_error)
                raise RuntimeError(f"Embedding model unavailable: {self._last_error}") from exc

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        model, backend = self._ensure_loaded()
        if backend == "direct_onnx_minilm":
            return model.encode(texts, batch_size=32)
        if backend == "sentence_transformers":
            vectors = model.encode(
                texts,
                batch_size=16,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
            return [vec.tolist() for vec in vectors]
        raw = model(texts)
        return [[float(x) for x in vec] for vec in raw]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]

    def health(self) -> EmbeddingHealth:
        if self._model is not None:
            label = (
                f"{self.model_name} (ONNX CPU)"
                if self._backend in {"direct_onnx_minilm", "chroma_onnx_minilm"}
                else f"{self.model_name} (SentenceTransformers)"
            )
            return EmbeddingHealth(
                model_name=label,
                device=self.device,
                loaded=True,
                available=True,
                dimension=self._dimension,
                status="ready",
                message=f"Embedding model '{label}' loaded on {self.device} (dim={self._dimension}).",
            )
        if self._last_error:
            return EmbeddingHealth(
                model_name=self.model_name,
                device=self.device,
                loaded=False,
                available=False,
                dimension=None,
                status="error",
                message=self._last_error,
            )
        backend = self._detect_backend()
        if backend in {"direct_onnx_minilm", "chroma_onnx_minilm"}:
            cached = backend == "direct_onnx_minilm"
            return EmbeddingHealth(
                model_name=f"{self.model_name} (ONNX CPU)",
                device="cpu",
                loaded=False,
                available=True,
                dimension=384,
                status="standby",
                message=(
                    "Cached ONNX all-MiniLM-L6-v2 runtime ready (CPU, 384-dim, zero PyTorch overhead)."
                    if cached
                    else "ChromaDB ONNX all-MiniLM-L6-v2 runtime ready (CPU, 384-dim)."
                ),
            )
        if backend == "sentence_transformers":
            return EmbeddingHealth(
                model_name=self.model_name,
                device=self._resolve_device(),
                loaded=False,
                available=True,
                dimension=None,
                status="standby",
                message=f"SentenceTransformers installed; '{self.model_name}' loads lazily on first use.",
            )
        return EmbeddingHealth(
            model_name=self.model_name,
            device="cpu",
            loaded=False,
            available=False,
            dimension=None,
            status="missing_dependency",
            message="Install 'chromadb' (ONNX MiniLM) or 'sentence-transformers' for local embeddings.",
        )


_PROVIDER_INSTANCE: LocalMiniLMProvider | None = None
_PROVIDER_LOCK = threading.Lock()


def get_embedding_provider(settings: Settings | None = None) -> LocalMiniLMProvider:
    global _PROVIDER_INSTANCE
    cfg = settings or get_settings()
    with _PROVIDER_LOCK:
        if (
            _PROVIDER_INSTANCE is None
            or _PROVIDER_INSTANCE.model_name != cfg.embedding_model_name
        ):
            _PROVIDER_INSTANCE = LocalMiniLMProvider(
                model_name=cfg.embedding_model_name,
                device=cfg.embedding_device,
            )
        return _PROVIDER_INSTANCE
