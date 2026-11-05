from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import quote_plus, urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
ENV_FILE = REPOSITORY_ROOT / ".env"

Environment = Literal["development", "test", "staging", "production"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


class Settings(BaseSettings):
    """Runtime configuration loaded from the process environment and root .env.

    There are no credential defaults. A local .env is created by the bootstrap
    script and is never committed.
    """

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Enterprise Agent OS API"
    app_version: str = "0.1.0"
    environment: Environment = "development"
    debug: bool = False
    log_level: LogLevel = "INFO"
    api_v1_prefix: str = "/api/v1"

    postgres_host: str = "127.0.0.1"
    postgres_port: int = Field(default=5432, ge=1, le=65535)
    postgres_db: str = "enterprise_agent_os"
    postgres_user: str = "eaos"
    postgres_password: SecretStr = Field(min_length=1)
    database_pool_size: int = Field(default=5, ge=1, le=50)
    database_pool_timeout_seconds: float = Field(default=5.0, gt=0, le=60)

    redis_url: str = "redis://127.0.0.1:6379/0"
    opa_url: str = "http://127.0.0.1:8181"
    readiness_timeout_seconds: float = Field(default=2.0, gt=0, le=30)

    api_cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # OIDC resource-server configuration. All three coordinates must be supplied
    # together; protected routes fail closed when they are absent.
    oidc_issuer_url: str | None = None
    oidc_audience: str | None = None
    oidc_jwks_url: str | None = None
    oidc_allowed_algorithms: str = "RS256"
    oidc_jwks_cache_ttl_seconds: int = Field(default=300, ge=30, le=3600)
    oidc_jwks_refresh_cooldown_seconds: int = Field(default=5, ge=1, le=120)
    oidc_clock_skew_seconds: int = Field(default=30, ge=0, le=300)
    oidc_http_timeout_seconds: float = Field(default=5.0, gt=0, le=30)
    oidc_max_token_length: int = Field(default=8192, ge=256, le=65536)

    @field_validator("oidc_issuer_url", "oidc_audience", "oidc_jwks_url", mode="before")
    @classmethod
    def normalize_optional_oidc_values(cls, value: object) -> object:
        if value is None:
            return None
        if not isinstance(value, str):
            return value
        normalized = value.strip()
        return normalized or None

    @field_validator("opa_url")
    @classmethod
    def validate_opa_url(cls, value: str) -> str:
        if not value.startswith(("http://", "https://")):
            raise ValueError("OPA_URL must be an http(s) URL")
        return value.rstrip("/")

    @field_validator("redis_url")
    @classmethod
    def validate_redis_url(cls, value: str) -> str:
        if not value.startswith(("redis://", "rediss://")):
            raise ValueError("REDIS_URL must use redis:// or rediss://")
        return value

    @model_validator(mode="after")
    def validate_oidc_configuration(self) -> Settings:
        configured = (
            self.oidc_issuer_url,
            self.oidc_audience,
            self.oidc_jwks_url,
        )
        if not any(configured):
            return self
        if not all(configured):
            raise ValueError(
                "OIDC_ISSUER_URL, OIDC_AUDIENCE, and OIDC_JWKS_URL must be configured together"
            )

        issuer = urlsplit(self.oidc_issuer_url or "")
        jwks = urlsplit(self.oidc_jwks_url or "")
        for name, parsed in (("OIDC_ISSUER_URL", issuer), ("OIDC_JWKS_URL", jwks)):
            if parsed.scheme not in ("http", "https") or not parsed.netloc:
                raise ValueError(f"{name} must be an absolute http(s) URL")
            if self.environment in ("staging", "production") and parsed.scheme != "https":
                raise ValueError(f"{name} must use HTTPS outside local development/test")
        if (issuer.scheme, issuer.netloc) != (jwks.scheme, jwks.netloc):
            if self.environment in ("staging", "production"):
                raise ValueError("OIDC_JWKS_URL must share the issuer origin outside local mode")
            # Local container DNS (for example keycloak:8080) may differ from
            # the browser-visible issuer host (localhost:8180). The configured
            # URL is still trusted configuration, never a token-supplied URL.
            if issuer.scheme != jwks.scheme:
                raise ValueError("OIDC_JWKS_URL must use the issuer scheme")
        issuer_path = issuer.path.rstrip("/")
        if not jwks.path.startswith(f"{issuer_path}/"):
            raise ValueError("OIDC_JWKS_URL must be below the configured issuer path")

        algorithms = self.oidc_algorithms
        if not algorithms:
            raise ValueError("OIDC_ALLOWED_ALGORITHMS must not be empty")
        if "none" in algorithms or any(algorithm.startswith("HS") for algorithm in algorithms):
            raise ValueError("OIDC_ALLOWED_ALGORITHMS must contain only asymmetric algorithms")
        supported = {
            "RS256",
            "RS384",
            "RS512",
            "ES256",
            "ES384",
            "ES512",
            "PS256",
            "PS384",
            "PS512",
        }
        if any(algorithm not in supported for algorithm in algorithms):
            raise ValueError("OIDC_ALLOWED_ALGORITHMS contains an unsupported algorithm")
        if len(set(algorithms)) != len(algorithms):
            raise ValueError("OIDC_ALLOWED_ALGORITHMS contains duplicate values")
        return self

    @property
    def oidc_configured(self) -> bool:
        return bool(self.oidc_issuer_url and self.oidc_audience and self.oidc_jwks_url)

    @property
    def oidc_algorithms(self) -> tuple[str, ...]:
        return tuple(
            algorithm.strip().upper()
            for algorithm in self.oidc_allowed_algorithms.split(",")
            if algorithm.strip()
        )

    @property
    def database_url(self) -> str:
        password = quote_plus(self.postgres_password.get_secret_value())
        user = quote_plus(self.postgres_user)
        return (
            f"postgresql+asyncpg://{user}:{password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.api_cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
