from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central application configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    app_name: str = "Agentic AI Suite"
    app_env: Literal["development", "staging", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    # LLM Provider
    groq_api_key: str = Field(..., min_length=1, description="API key for Groq LLM")
    default_model: str = "llama-3.3-70b-versatile"

    # Database & Persistence
    database_url: str = "sqlite:///./data/agentic_suite.db"

    # API Governance
    api_rate_limit_per_min: int = Field(default=60, ge=1)


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance so .env is parsed once."""
    return Settings()