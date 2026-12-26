"""Application settings, kept separate from migration-only credentials."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from .config import WORKSPACE


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=WORKSPACE / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
        env_ignore_empty=True,
    )
    jwt_secret: SecretStr = Field(min_length=32)
    jwt_hours: int = Field(default=168, ge=1, le=720)
    cookie_secure: bool = False
    study_timezone: str = "Asia/Shanghai"
    grading_review_threshold: float = Field(default=0.8, ge=0, le=1)
    grading_max_pages: int = Field(default=50, ge=1, le=500)
    grading_max_edge: int = Field(default=2200, ge=800, le=4096)
    storage_root: Path = WORKSPACE / "storage"
    file_limit_mb: int = Field(default=100, ge=1)
    batch_limit_mb: int = Field(default=512, ge=1)
    llm_base_url: str | None = None
    llm_api_key: SecretStr | None = None
    llm_model: str | None = None
    llm_vision_model: str | None = None
    llm_timeout: int = Field(default=120, ge=1)
    model_root: Path = WORKSPACE / "storage" / "models"
    embedding_url: str | None = None
    reranker_url: str | None = None
    embedding_api_key: SecretStr | None = None
    embedding_model: str = "BAAI/bge-m3"
    reranker_model: str = "BAAI/bge-reranker-v2-m3"
    rerank: bool = True
    inference_threads: int = Field(default=4, ge=1, le=32)
    mineru_url: str | None = None
    mineru_token: SecretStr | None = None
    mineru_timeout: int = Field(default=300, ge=10, le=3600)
    index_worker: bool = True
    pdf_browser_channel: str | None = None


@lru_cache
def settings() -> Settings:
    return Settings()
