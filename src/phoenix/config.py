from __future__ import annotations

from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    url: str = "postgresql+asyncpg://phoenix:phoenix@localhost:5432/phoenix_aas"
    pool_size: int = 20
    max_overflow: int = 10
    echo: bool = False

    model_config = SettingsConfigDict(env_prefix="DATABASE_")


class RedisSettings(BaseSettings):
    url: str = "redis://localhost:6379/0"
    max_connections: int = 50

    model_config = SettingsConfigDict(env_prefix="REDIS_")


class LLMSettings(BaseSettings):
    mode: str = "local" # local, remote, or mock
    model_path: str = "./models/llama-3-8b-Q4_K_M.gguf"
    n_ctx: int = 8192
    n_gpu_layers: int = -1
    n_threads: int = 8
    max_tokens: int = 2048
    temperature: float = 0.7
    remote_url: str = "http://inference-server:8000/v1"
    api_key: str = "sk-placeholder"

    model_config = SettingsConfigDict(env_prefix="LLM_")


class EmbeddingSettings(BaseSettings):
    model_name: str = "all-MiniLM-L6-v2"
    device: str = "cpu"
    dimension: int = 384

    model_config = SettingsConfigDict(env_prefix="EMBEDDING_")


class AuthSettings(BaseSettings):
    secret_key: str = "change-me-in-production"
    algorithm: str = "HS256"
    expiration_hours: int = 24

    model_config = SettingsConfigDict(env_prefix="JWT_")


class RoutingSettings(BaseSettings):
    default_k: int = 2
    threshold: float = 0.15
    lateral_query_timeout: float = 5.0
    bus_type: str = "local" # local or redis
    use_semantic_cache: bool = True
    semantic_cache_threshold: float = 0.95

    model_config = SettingsConfigDict(env_prefix="")


class Settings(BaseSettings):
    env: str = "development"
    log_level: str = "INFO"
    cors_origins: List[str] = Field(default_factory=lambda: ["http://localhost:3000"])
    otel_exporter_otlp_endpoint: str = "http://otel-collector:4317"

    db: DatabaseSettings = Field(default_factory=DatabaseSettings)
    redis: RedisSettings = Field(default_factory=RedisSettings)
    llm: LLMSettings = Field(default_factory=LLMSettings)
    embedding: EmbeddingSettings = Field(default_factory=EmbeddingSettings)
    auth: AuthSettings = Field(default_factory=AuthSettings)
    routing: RoutingSettings = Field(default_factory=RoutingSettings)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_nested_delimiter="__",
        extra="ignore",
    )

    @property
    def is_production(self) -> bool:
        return self.env == "production"


def get_settings() -> Settings:
    return Settings()
