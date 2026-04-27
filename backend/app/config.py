"""Application configuration loaded from environment variables."""

from __future__ import annotations

from enum import Enum
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class LLMProvider(str, Enum):
    """Supported LLM providers."""

    openai = "openai"
    gemini = "gemini"


class Settings(BaseSettings):
    """Application settings sourced from environment variables / .env."""

    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000

    DATABASE_URL: str

    LLM_PROVIDER: LLMProvider = LLMProvider.openai

    OPENAI_API_KEY: str | None = None
    OPENAI_BASE_URL: str | None = None

    GEMINI_API_KEY: str | None = None
    GEMINI_BASE_URL: str = "https://generativelanguage.googleapis.com/v1beta/openai/"

    DEFAULT_MODEL: str = "gpt-4.1-mini"
    GEMINI_MODEL: str = "gemini-2.0-flash-exp"

    LOG_LEVEL: str = "INFO"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return a memoized Settings instance."""

    return Settings()  # type: ignore[call-arg]
