"""Local Ollama HTTP client with health checks, model detection, timeout, and error handling."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any

import httpx

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


class OllamaError(RuntimeError):
    """Base error for local Ollama runtime failures."""


class OllamaUnavailableError(OllamaError):
    """Raised when the Ollama daemon cannot be reached."""


class OllamaTimeoutError(OllamaError):
    """Raised when a local inference request exceeds timeout."""


class OllamaModelNotFoundError(OllamaError):
    """Raised when the configured model is not present in Ollama."""


@dataclass(frozen=True)
class OllamaModelInfo:
    name: str
    size_bytes: int | None = None
    parameter_size: str | None = None
    quantization_level: str | None = None
    family: str | None = None
    context_length: int | None = None
    format: str | None = None
    capabilities: list[str] = field(default_factory=list)
    modified_at: str | None = None


@dataclass(frozen=True)
class OllamaHealth:
    reachable: bool
    base_url: str
    configured_model: str
    model_available: bool
    status: str
    message: str
    models: list[OllamaModelInfo] = field(default_factory=list)
    active_model_info: OllamaModelInfo | None = None


@dataclass(frozen=True)
class OllamaGenerationResult:
    content: str
    model: str
    latency_ms: float
    prompt_eval_count: int | None = None
    eval_count: int | None = None


def _parse_model_info(raw: dict[str, Any]) -> OllamaModelInfo:
    details = raw.get("details") if isinstance(raw.get("details"), dict) else {}
    return OllamaModelInfo(
        name=str(raw.get("name") or raw.get("model") or "unknown"),
        size_bytes=raw.get("size") if isinstance(raw.get("size"), int) else None,
        parameter_size=str(details.get("parameter_size")) if details.get("parameter_size") else None,
        quantization_level=(
            str(details.get("quantization_level")) if details.get("quantization_level") else None
        ),
        family=str(details.get("family")) if details.get("family") else None,
        context_length=details.get("context_length") if isinstance(details.get("context_length"), int) else None,
        format=str(details.get("format")) if details.get("format") else None,
        capabilities=[str(c) for c in raw.get("capabilities", [])] if isinstance(raw.get("capabilities"), list) else [],
        modified_at=str(raw.get("modified_at")) if raw.get("modified_at") else None,
    )


def _model_matches(installed: str, target: str) -> bool:
    inst = installed.strip().lower()
    tgt = target.strip().lower()
    if inst == tgt:
        return True
    if ":" not in tgt and inst == f"{tgt}:latest":
        return True
    return False


class OllamaClient:
    """Thin synchronous client wrapping Ollama's local REST API."""

    def __init__(
        self,
        *,
        base_url: str = "http://localhost:11434",
        model_name: str = "qwen2.5:1.5b",
        timeout_seconds: float = 90.0,
        temperature: float = 0.2,
        max_tokens: int = 768,
        num_ctx: int = 4096,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model_name = model_name
        self.timeout_seconds = timeout_seconds
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.num_ctx = num_ctx
        self._transport = transport

    @classmethod
    def from_settings(cls, settings: Settings | None = None) -> OllamaClient:
        cfg = settings or get_settings()
        return cls(
            base_url=cfg.ollama_base_url,
            model_name=cfg.base_model_name,
            timeout_seconds=cfg.ollama_timeout_seconds,
            temperature=cfg.ollama_temperature,
            max_tokens=cfg.ollama_max_tokens,
            num_ctx=cfg.ollama_num_ctx,
        )

    def _client(self, timeout: float | None = None) -> httpx.Client:
        return httpx.Client(
            base_url=self.base_url,
            timeout=timeout if timeout is not None else self.timeout_seconds,
            transport=self._transport,
        )

    def list_models(self) -> list[OllamaModelInfo]:
        """Retrieve installed models from local Ollama `/api/tags`."""
        try:
            with self._client(timeout=min(self.timeout_seconds, 10.0)) as client:
                resp = client.get("/api/tags")
                resp.raise_for_status()
                payload = resp.json()
        except httpx.TimeoutException as exc:
            raise OllamaTimeoutError(f"Timed out contacting Ollama at {self.base_url}.") from exc
        except httpx.HTTPError as exc:
            raise OllamaUnavailableError(
                f"Ollama is unreachable at {self.base_url} ({exc.__class__.__name__})."
            ) from exc

        raw_models = payload.get("models", []) if isinstance(payload, dict) else []
        return [_parse_model_info(m) for m in raw_models if isinstance(m, dict)]

    def check_health(self, *, ai_enabled: bool = True) -> OllamaHealth:
        """Inspect Ollama reachability and whether the configured model is installed."""
        if not ai_enabled:
            return OllamaHealth(
                reachable=False,
                base_url=self.base_url,
                configured_model=self.model_name,
                model_available=False,
                status="disabled",
                message="Local AI is disabled via AI_ENABLED=false.",
            )
        try:
            models = self.list_models()
        except OllamaTimeoutError as exc:
            return OllamaHealth(
                reachable=False,
                base_url=self.base_url,
                configured_model=self.model_name,
                model_available=False,
                status="timeout",
                message=str(exc),
            )
        except OllamaUnavailableError as exc:
            return OllamaHealth(
                reachable=False,
                base_url=self.base_url,
                configured_model=self.model_name,
                model_available=False,
                status="unavailable",
                message=str(exc),
            )

        matched = next((m for m in models if _model_matches(m.name, self.model_name)), None)
        if matched is None:
            return OllamaHealth(
                reachable=True,
                base_url=self.base_url,
                configured_model=self.model_name,
                model_available=False,
                status="model_missing",
                message=(
                    f"Ollama is running, but model '{self.model_name}' was not found. "
                    f"Installed: {', '.join(m.name for m in models) or 'none'}."
                ),
                models=models,
            )

        return OllamaHealth(
            reachable=True,
            base_url=self.base_url,
            configured_model=self.model_name,
            model_available=True,
            status="ready",
            message=f"Ollama is connected and model '{matched.name}' is ready.",
            models=models,
            active_model_info=matched,
        )

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        format_json: bool = False,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> OllamaGenerationResult:
        """Execute local non-streaming chat completion via Ollama `/api/chat`."""
        body: dict[str, Any] = {
            "model": self.model_name,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": self.temperature if temperature is None else temperature,
                "num_predict": self.max_tokens if max_tokens is None else max_tokens,
                "num_ctx": self.num_ctx,
            },
        }
        if format_json:
            body["format"] = "json"

        start = time.perf_counter()
        try:
            with self._client() as client:
                resp = client.post("/api/chat", json=body)
                if resp.status_code == 404:
                    raise OllamaModelNotFoundError(
                        f"Model '{self.model_name}' is not available in Ollama."
                    )
                resp.raise_for_status()
                payload = resp.json()
        except OllamaModelNotFoundError:
            raise
        except httpx.TimeoutException as exc:
            raise OllamaTimeoutError(
                f"Ollama inference timed out after {self.timeout_seconds}s."
            ) from exc
        except httpx.HTTPError as exc:
            raise OllamaUnavailableError(
                f"Ollama request failed ({exc.__class__.__name__})."
            ) from exc

        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
        message = payload.get("message") if isinstance(payload, dict) else {}
        content = str(message.get("content", "")).strip() if isinstance(message, dict) else ""
        return OllamaGenerationResult(
            content=content,
            model=str(payload.get("model") or self.model_name),
            latency_ms=elapsed_ms,
            prompt_eval_count=payload.get("prompt_eval_count"),
            eval_count=payload.get("eval_count"),
        )
