from dataclasses import dataclass
from functools import lru_cache
import os


@dataclass(frozen=True)
class Settings:
    app_name: str = "Agentic AI Suite"
    app_env: str = os.getenv("APP_ENV", "development")
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./data/agentic_ai.db")
    sqlite_db_path: str = os.getenv("SQLITE_DB_PATH", "./data/agentic_ai.db")
    groq_api_key: str | None = os.getenv("GROQ_API_KEY")
    groq_model: str = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    mcp_search_url: str | None = os.getenv("MCP_SEARCH_URL")

    @property
    def environment(self) -> str:
        return self.app_env


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
