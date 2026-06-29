from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    openai_api_key: SecretStr
    env: str = "dev"
    log_level: str = "INFO"
    default_model: str = "gpt-4o"
    cheap_model: str = "gpt-4o-mini"
    embedding_model: str = "text-embedding-3-small"
    qdrant_url: str = "http://localhost:6333"
    database_url: str = "postgresql+asyncpg://localhost/copyforge"
    redis_url: str = "redis://localhost:6379"
    rate_limit: str = "30/minute"


@lru_cache
def get_settings() -> Settings:
    return Settings()
