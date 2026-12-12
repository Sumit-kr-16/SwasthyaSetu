"""Environment-driven application configuration for SwasthyaSetu."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    log_level: str = "INFO"
    offline_mode: bool = True
    local_gpu_mode: bool = False
    local_models_dir: Path = Path("models")
    whisper_model_size: str = "small"

    # Module 2: Interactive Chat VLM
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"

    # Module 3A: Zero-Shot Medical Vision Scorer
    hf_api_token: str = ""
    medsiglip_model_id: str = "google/medsiglip-448"

    # Module 1 & 5: Multilingual NLP Gateway
    sarvam_api_key: str = ""
    google_translate_api_key: str = ""

    # Module 4: RAG & Vector Store
    embedding_model: str = "BAAI/bge-m3"
    knowledge_index_dir: Path = Path("knowledge_base/index")

    # Upload constraints
    max_upload_bytes: int = 5 * 1024 * 1024  # 5 MB


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
