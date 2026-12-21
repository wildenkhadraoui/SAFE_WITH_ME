"""Application configuration using Pydantic Settings."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed runtime configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application identity
    app_name: str = "SAFE_WITH_ME"
    app_full_title: str = (
        "SAFE_WITH_ME — AI-Powered Security Operations and Threat Intelligence Platform"
    )
    app_env: Literal["development", "testing", "staging", "production"] = "development"
    app_debug: bool = False
    api_v1_prefix: str = "/api/v1"
    app_version: str = "0.1.0"
    current_phase: str = "Phase 16 — Final Release, Project Polish & Professional Portfolio"
    log_format: Literal["text", "json"] = "text"
    enable_api_docs: bool = True

    # CORS
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000"

    # Security defaults
    secret_key: str = Field(default="dev-only-insecure-placeholder-change-me")

    # Safety guardrails — autonomous destructive actions must remain disabled by default
    enable_autonomous_response: bool = False
    response_simulation_mode: bool = True

    # Database (PostgreSQL is the primary deployment database)
    database_url: str = (
        "postgresql+psycopg://safe_with_me_user:change_me_dev_only@localhost:5432/safe_with_me"
    )

    # Optional integrations (Phases 2+)
    wazuh_enabled: bool = False
    wazuh_api_url: str = ""
    wazuh_api_user: str = ""
    wazuh_api_password: str = ""
    wazuh_verify_ssl: bool = True
    wazuh_timeout_seconds: float = 10.0

    suricata_enabled: bool = False
    suricata_eve_log_path: str = ""

    # Optional threat intelligence API keys (checked for presence only; never exposed)
    virustotal_api_key: str = ""
    abuseipdb_api_key: str = ""
    otx_api_key: str = ""

    # Configurable detection & correlation defaults
    default_correlation_window_minutes: int = 30

    # Local AI / Ollama (Phase 4)
    ai_enabled: bool = True
    ollama_base_url: str = "http://localhost:11434"
    base_model_name: str = "qwen2.5:1.5b"
    ollama_timeout_seconds: float = 90.0
    ollama_max_tokens: int = 768
    ollama_temperature: float = 0.2
    ollama_num_ctx: int = 4096
    ai_optional_api_key: str = ""
    finetuned_model_name: str = ""
    finetuned_adapter_path: str = ""

    # Local RAG & Knowledge Intelligence (Phase 5)
    rag_enabled: bool = True
    chroma_persist_dir: str = "./chroma_db"
    chroma_collection_name: str = "safe_with_me_kb"
    embedding_model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_device: Literal["cpu", "cuda", "auto"] = "cpu"
    rag_chunk_size: int = 750
    rag_chunk_overlap: int = 120
    rag_top_k: int = 3
    rag_min_score: float = 0.20
    rag_hybrid_alpha: float = 0.50
    rag_rerank_enabled: bool = True
    rag_max_upload_mb: int = 15
    rag_upload_dir: str = "./uploads/knowledge_base"

    # Dataset Engineering & Evaluation (Phase 6)
    dataset_storage_dir: str = "./data/datasets"
    dataset_max_upload_mb: int = 50
    dataset_default_seed: int = 42

    # Authentication, Sessions & Rate Limiting (Phase 8)
    session_ttl_minutes: int = 480
    login_rate_limit_max: int = 10
    login_rate_limit_window_seconds: int = 60
    account_lockout_threshold: int = 5
    account_lockout_minutes: int = 15
    allow_first_user_bootstrap_admin: bool = True
    bootstrap_admin_username: str = ""
    bootstrap_admin_email: str = ""
    bootstrap_admin_password: str = ""

    @field_validator("cors_origins")
    @classmethod
    def normalize_cors(cls, value: str) -> str:
        return value.strip()

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def virustotal_configured(self) -> bool:
        return bool(self.virustotal_api_key.strip())

    @property
    def abuseipdb_configured(self) -> bool:
        return bool(self.abuseipdb_api_key.strip())

    @property
    def otx_configured(self) -> bool:
        return bool(self.otx_api_key.strip())

    def validate_production_readiness(self) -> list[str]:
        """Return concrete security/config errors when running in production mode."""
        errors: list[str] = []
        if self.app_env != "production":
            return errors
        if self.app_debug:
            errors.append("APP_DEBUG must be false when APP_ENV=production.")
        if self.enable_autonomous_response:
            errors.append("ENABLE_AUTONOMOUS_RESPONSE must remain false.")
        insecure_secrets = {
            "",
            "dev-only-insecure-placeholder-change-me",
            "change_me_dev_only_secret_key",
            "CHANGE_ME_TO_A_SECURE_RANDOM_SECRET_KEY",
        }
        if self.secret_key in insecure_secrets or len(self.secret_key) < 32:
            errors.append("SECRET_KEY must be a random value of at least 32 characters in production.")
        if "change_me_dev_only" in self.database_url or "CHANGE_ME_" in self.database_url:
            errors.append("DATABASE_URL contains an insecure placeholder password.")
        if "*" in self.cors_origin_list:
            errors.append("CORS_ORIGINS must not contain wildcard '*' in production.")
        return errors


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
