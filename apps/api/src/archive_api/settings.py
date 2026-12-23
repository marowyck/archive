"""Configuration from environment variables. See .env.example."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ARCHIVE_", extra="ignore")

    database_url: str = "postgresql+psycopg://archive:archive@localhost:5432/archive"
    redis_url: str = "redis://localhost:6379/0"
    secret_key: SecretStr = Field(min_length=32)
    public_url: str = "http://localhost:3000"
    allow_registration: bool = True
    proxies_in_front: int = 0  # reverse proxies between visitors and the web container
    registrations_per_hour: int = 10  # from one address
    session_days: int = 14
    invitation_days: int = 7

    s3_endpoint: str = "http://localhost:8333"
    s3_region: str = "us-east-1"
    s3_bucket: str = "archive"
    s3_access_key: str = ""
    s3_secret_key: SecretStr = SecretStr("")

    max_upload_bytes: int = 100 * 1024 * 1024
    download_link_seconds: int = 300
    max_page_bytes: int = 20 * 1024 * 1024  # of a page added by its address
    ocr_languages: str = "eng+por"  # empty turns OCR off
    extraction_seconds: int = 900
    extraction_memory_mb: int = 2048
    pipeline_seconds: int = 3600

    embedding_provider: Literal["local", "openai"] = "local"
    models_folder: str = "/models"
    # For any server with the OpenAI format, such as Ollama. Not used by the local model.
    embedding_url: str = ""
    embedding_key: SecretStr = SecretStr("")
    embedding_model: str = ""
    embedding_dimensions: int = Field(default=1536, ge=8, le=2000)  # limit of the index

    # Reads each question together with the passages found, to put them in a better order.
    # "local" is the model in the image. "http" is a server with the format of Cohere and Jina.
    rerank_provider: Literal["", "local", "http"] = ""
    rerank_url: str = ""
    rerank_key: SecretStr = SecretStr("")
    rerank_model: str = ""
    rerank_passages: int = Field(default=12, ge=2, le=50)

    # The model that writes answers. Empty turns answers off, and everything else keeps working.
    ai_provider: Literal["", "anthropic", "openai"] = ""
    ai_url: str = ""
    ai_key: SecretStr = SecretStr("")
    ai_model: str = ""
    ai_temperature: float | None = None
    ai_context_tokens: int = Field(default=3000, ge=500, le=100_000)  # of passages per question

    @field_validator("ai_temperature", mode="before")
    @classmethod
    def _empty_is_none(cls, value: object) -> object:
        return None if value == "" else value

    @property
    def secure_cookies(self) -> bool:
        return self.public_url.startswith("https://")

    @model_validator(mode="after")
    def _check(self) -> Settings:
        if self.secret_key.get_secret_value().startswith("change-me"):
            raise ValueError("ARCHIVE_SECRET_KEY still has the example value")
        if self.embedding_provider == "openai" and not (
            self.embedding_url and self.embedding_model
        ):
            raise ValueError("Set ARCHIVE_EMBEDDING_URL and ARCHIVE_EMBEDDING_MODEL")
        if self.rerank_provider == "http" and not (self.rerank_url and self.rerank_model):
            raise ValueError("Set ARCHIVE_RERANK_URL and ARCHIVE_RERANK_MODEL")
        if self.ai_provider == "openai" and not (self.ai_url and self.ai_model):
            raise ValueError("Set ARCHIVE_AI_URL and ARCHIVE_AI_MODEL")
        if self.ai_provider == "anthropic" and not self.ai_key.get_secret_value():
            raise ValueError("Set ARCHIVE_AI_KEY")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
