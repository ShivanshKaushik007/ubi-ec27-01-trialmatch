"""Application settings loaded from environment variables (Twelve-Factor App).

Every secret and runtime setting comes from `.env` or container environment variables —
never hard-coded in source files.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "TrialMatch"
    app_env: str = "development"
    log_level: str = "INFO"

    # Database
    database_url: str = (
        "postgresql+psycopg://trialmatch:change-me-local-only@localhost:5432/trialmatch"
    )

    # JWT / Auth
    jwt_secret: str = "dev-only-change-in-env-file"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60

    # Seed demo users (local development only)
    demo_coordinator_email: str = "coordinator@trialmatch.local"
    demo_coordinator_password: str = "change-me-coord-pass"
    demo_approver_email: str = "approver@trialmatch.local"
    demo_approver_password: str = "change-me-approver-pass"

    # CORS
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    # Embeddings & LLM
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dim: int = 384
    llm_provider: str = "ollama"
    ollama_base_url: str = "http://localhost:11434"
    llm_model: str = "qwen2.5:7b"
    llm_temperature: float = 0.1
    llm_timeout_seconds: int = 90
    llm_api_key: str = ""
    llm_api_base_url: str = ""

    # RAG & Agent
    rag_top_k: int = 10
    rag_min_similarity: float = 0.25
    agent_max_steps: int = 8
    agent_timeout_seconds: int = 90

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Cache settings so `.env` is read once per process."""
    return Settings()
