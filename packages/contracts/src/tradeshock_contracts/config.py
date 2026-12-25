"""Strict, fail-fast startup configuration validated with Pydantic v2."""

from __future__ import annotations

from enum import StrEnum
from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Environment(StrEnum):
    """Supported deployment environments."""

    DEVELOPMENT = "development"
    TEST = "test"
    PRODUCTION = "production"


class AppSettings(BaseSettings):
    """Validated runtime settings for TradeShock API and workers."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    environment: Environment = Environment.DEVELOPMENT
    log_level: str = "INFO"
    service_name: str = "tradeshock-api"

    database_url: str = Field(
        default="postgresql+psycopg://tradeshock:tradeshock_dev@localhost:5432/tradeshock",
        min_length=1,
    )
    db_connect_timeout_seconds: float = Field(default=5.0, gt=0.0, le=60.0)
    db_echo: bool = False

    session_secret: SecretStr = Field(
        default=SecretStr("dev-only-insecure-secret-change-before-production-0000"),
    )
    session_cookie_name: str = Field(default="tradeshock_session", min_length=1)
    session_ttl_seconds: int = Field(default=86400, ge=300, le=2592000)
    access_token_ttl_seconds: int = Field(default=900, ge=60, le=3600)
    session_cookie_secure: bool = False

    argon2_time_cost: int = Field(default=2, ge=1, le=10)
    argon2_memory_cost_kib: int = Field(default=19456, ge=8192, le=1048576)
    argon2_parallelism: int = Field(default=1, ge=1, le=8)

    api_host: str = "127.0.0.1"
    api_port: int = Field(default=8000, ge=1, le=65535)
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    external_http_timeout_seconds: float = Field(default=10.0, gt=0.0, le=120.0)

    llm_base_url: str | None = None
    llm_api_key: SecretStr | None = None
    llm_model: str | None = None
    openrouter_api_key: SecretStr | None = None
    model_name: str | None = None
    groq_api_key: SecretStr | None = None
    groq_base_url: str = "https://api.groq.com/openai"
    groq_fallback_model: str | None = None
    groq_secondary_fallback_model: str | None = None
    llm_timeout_seconds: float = Field(default=15.0, gt=0.0, le=120.0)
    llm_max_retries: int = Field(default=2, ge=0, le=5)
    llm_max_tokens: int = Field(default=1024, ge=1, le=32768)
    agent_live_llm_enabled: bool = False
    monitoring_email_enabled: bool = False
    action_dispatch_enabled: bool = False
    action_receiver_base_url: str | None = None
    action_receiver_token: SecretStr | None = None
    action_dispatch_timeout_seconds: float = Field(default=10.0, gt=0.0, le=60.0)
    action_dispatch_max_retries: int = Field(default=3, ge=0, le=5)

    embedding_backend: Literal["hash", "local", "provider"] = "local"
    embedding_base_url: str | None = None
    embedding_api_key: SecretStr | None = None
    embedding_model: str | None = None
    local_embedding_model: str = Field(default="BAAI/bge-small-en-v1.5", min_length=1)
    embedding_cache_dir: str | None = None

    otel_exporter_otlp_endpoint: str | None = None
    otel_console_export: bool = False

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        """Ensure DATABASE_URL specifies a supported PostgreSQL scheme."""
        allowed_prefixes = (
            "postgresql://",
            "postgresql+psycopg://",
            "postgresql+asyncpg://",
            "sqlite://",
            "sqlite+aiosqlite://",
        )
        if not value.startswith(allowed_prefixes):
            raise ValueError("DATABASE_URL must use a supported postgresql or sqlite scheme.")
        return value

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, value: str) -> str:
        """Normalize and restrict log level."""
        upper = value.upper()
        if upper not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError(f"Unsupported LOG_LEVEL: {value!r}")
        return upper

    @field_validator(
        "llm_base_url",
        "embedding_base_url",
        "otel_exporter_otlp_endpoint",
        "action_receiver_base_url",
    )
    @classmethod
    def normalize_optional_url(cls, value: str | None) -> str | None:
        """Convert blank strings to None and enforce http(s) scheme when set."""
        if value is None or not value.strip():
            return None
        cleaned = value.strip()
        if not cleaned.startswith(("http://", "https://")):
            raise ValueError("Optional URL settings must start with http:// or https://.")
        return cleaned.rstrip("/")

    @field_validator(
        "llm_model", "embedding_model", "groq_fallback_model", "groq_secondary_fallback_model"
    )
    @classmethod
    def normalize_optional_model(cls, value: str | None) -> str | None:
        """Convert empty model strings to None."""
        if value is None or not value.strip():
            return None
        return value.strip()

    @field_validator("local_embedding_model")
    @classmethod
    def normalize_local_embedding_model(cls, value: str) -> str:
        """Strip whitespace and reject an empty local embedding model name."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("LOCAL_EMBEDDING_MODEL must be non-empty.")
        return cleaned

    @field_validator("embedding_cache_dir")
    @classmethod
    def normalize_embedding_cache_dir(cls, value: str | None) -> str | None:
        """Convert a blank cache directory to None."""
        if value is None or not value.strip():
            return None
        return value.strip()

    @field_validator("groq_base_url")
    @classmethod
    def validate_groq_base_url(cls, value: str) -> str:
        """Ensure GROQ_BASE_URL uses http(s) and has no trailing slash."""
        cleaned = value.strip()
        if not cleaned.startswith(("http://", "https://")):
            raise ValueError("GROQ_BASE_URL must start with http:// or https://.")
        return cleaned.rstrip("/")

    @model_validator(mode="after")
    def validate_production_guards(self) -> AppSettings:
        """Enforce strong secret and cookie hygiene in production and resolve aliases."""
        secret_value = self.session_secret.get_secret_value()
        if len(secret_value) < 32:
            raise ValueError("SESSION_SECRET must be at least 32 characters long.")
        if self.environment is Environment.PRODUCTION:
            if "dev-only" in secret_value or "replace-with" in secret_value:
                raise ValueError("SESSION_SECRET must be replaced with a random production secret.")
            if not self.session_cookie_secure:
                raise ValueError("SESSION_COOKIE_SECURE must be true in production.")
        if self.llm_api_key is None and self.openrouter_api_key is not None:
            object.__setattr__(self, "llm_api_key", self.openrouter_api_key)
            if self.llm_base_url is None:
                object.__setattr__(self, "llm_base_url", "https://openrouter.ai/api")
        if self.llm_model is None and self.model_name and self.model_name.strip():
            object.__setattr__(self, "llm_model", self.model_name.strip())
        if self.groq_api_key is not None and self.groq_fallback_model is None:
            object.__setattr__(self, "groq_fallback_model", "qwen/qwen3.8-27b")
        if self.groq_api_key is not None and self.groq_secondary_fallback_model is None:
            object.__setattr__(self, "groq_secondary_fallback_model", "openai/gpt-oss-120b")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        """Return parsed, non-empty CORS origins."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def async_database_url(self) -> str:
        """Return an async-compatible SQLAlchemy URL."""
        if self.database_url.startswith("postgresql://"):
            return self.database_url.replace("postgresql://", "postgresql+psycopg://", 1)
        return self.database_url


@lru_cache(maxsize=1)
def load_settings() -> AppSettings:
    """Load and cache validated application settings."""
    return AppSettings()
