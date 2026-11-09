from __future__ import annotations

import os
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import quote_plus, urlsplit
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
ENV_FILE = REPOSITORY_ROOT / ".env"
PROTECTED_API_ENV_FILE = Path(r"C:\ProgramData\EAOS\config\api.env")
PROTECTED_MIGRATION_ENV_FILE = Path(r"C:\ProgramData\EAOS\secrets\migration.env")

TEST_DB_MARKER = "eaos-disposable-pg-v1"
TEST_MIGRATION_MARKER = "eaos-disposable-migration-v1"
_TEST_ENV_PREFIX = "EAOS_TEST_"
_TEST_ENV_ALLOWED = frozenset(
    {
        "EAOS_TEST_DB_MARKER",
        "EAOS_TEST_RUN_ID",
        "EAOS_TEST_DATABASE_HOST",
        "EAOS_TEST_DATABASE_PORT",
        "EAOS_TEST_DATABASE_NAME",
        "EAOS_TEST_RUNTIME_USER",
        "EAOS_TEST_RUNTIME_PASSWORD_FILE",
        "EAOS_TEST_MIGRATION_USER",
        "EAOS_TEST_MIGRATION_PASSWORD_FILE",
        "EAOS_TEST_MIGRATION_MARKER",
    }
)
_TEST_RUN_SUFFIX = re.compile(r"^[0-9a-f]{32}$")

_MIGRATION_ALLOWED_KEYS = frozenset(
    {
        "POSTGRES_HOST",
        "POSTGRES_PORT",
        "POSTGRES_DB",
        "POSTGRES_USER",
        "POSTGRES_PASSWORD",
    }
)
_MIGRATION_REQUIRED_KEYS = frozenset(
    {
        "POSTGRES_HOST",
        "POSTGRES_PORT",
        "POSTGRES_DB",
        "POSTGRES_USER",
        "POSTGRES_PASSWORD",
    }
)

Environment = Literal["development", "test", "staging", "production"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


class AppSettings(BaseSettings):
    """API-runtime configuration.

    Reads only the process environment. It must not read the repository-root
    .env, which contains the migration-owner credential. MigrationSettings is
    a separate Alembic-only model.
    """

    model_config = SettingsConfigDict(
        env_file=None,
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

    # Runtime application identity only. The API must never default to eaos.
    app_db_user: str = Field(default="eaos_app", min_length=1)
    app_db_password: SecretStr | None = None
    database_pool_size: int = Field(default=5, ge=1, le=50)
    database_pool_timeout_seconds: float = Field(default=5.0, gt=0, le=60)

    redis_url: str = "redis://127.0.0.1:6379/0"
    opa_url: str = "http://127.0.0.1:8181"
    readiness_timeout_seconds: float = Field(default=2.0, gt=0, le=30)

    deepseek_api_key: SecretStr | None = None
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-flash"
    deepseek_timeout_seconds: float = Field(default=60.0, gt=0, le=120)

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

    @field_validator("deepseek_api_key", mode="before")
    @classmethod
    def normalize_deepseek_key(cls, value: object) -> object:
        if value is None:
            return None
        if isinstance(value, str):
            normalized = value.strip()
            return normalized or None
        return value

    @field_validator("deepseek_base_url")
    @classmethod
    def validate_deepseek_base_url(cls, value: str) -> str:
        normalized = value.strip().rstrip("/")
        parsed = urlsplit(normalized)
        if parsed.scheme != "https" or not parsed.netloc:
            raise ValueError("DEEPSEEK_BASE_URL must be an absolute HTTPS URL")
        return normalized

    @field_validator("deepseek_model")
    @classmethod
    def validate_deepseek_model(cls, value: str) -> str:
        if value != "deepseek-flash":
            raise ValueError("DEEPSEEK_MODEL must be deepseek-flash")
        return value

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
    def validate_oidc_configuration(self) -> AppSettings:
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
        if self.app_db_password is None:
            raise ValueError("APP_DB_PASSWORD is required for the API runtime role")
        password = quote_plus(self.app_db_password.get_secret_value())
        user = quote_plus(self.app_db_user)
        return (
            f"postgresql+asyncpg://{user}:{password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.api_cors_origins.split(",") if origin.strip()]


class MigrationSettings(BaseModel):
    """Migration/bootstrap-only configuration.

    Imported only by Alembic and explicit bootstrap tooling. Values are loaded
    explicitly from the protected migration env file by
    get_migration_settings(); this model has no implicit environment source.
    """

    model_config = ConfigDict(extra="forbid")

    postgres_host: str = "127.0.0.1"
    postgres_port: int = Field(default=5432, ge=1, le=65535)
    postgres_db: str = "enterprise_agent_os"
    postgres_user: str = "eaos"
    postgres_password: SecretStr | None = None

    @property
    def migration_database_url(self) -> str:
        if self.postgres_password is None:
            raise ValueError("POSTGRES_PASSWORD is required for migrations")
        password = quote_plus(self.postgres_password.get_secret_value())
        user = quote_plus(self.postgres_user)
        return (
            f"postgresql+asyncpg://{user}:{password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


class RecoverySettings(BaseSettings):
    """Worker-only recovery database identity.

    This deliberately has its own environment prefix and no API fallback. A
    missing password or non-worker identity fails closed.
    """

    model_config = SettingsConfigDict(
        env_prefix="RECOVERY_",
        env_file=None,
        case_sensitive=False,
        extra="ignore",
    )

    postgres_host: str = "127.0.0.1"
    postgres_port: int = Field(default=5432, ge=1, le=65535)
    postgres_db: str = "enterprise_agent_os"
    db_user: str = "eaos_recovery"
    db_password: SecretStr | None = None
    interval_seconds: int = Field(default=60, ge=5, le=3600)

    @model_validator(mode="after")
    def validate_worker_identity(self) -> RecoverySettings:
        if self.db_user != "eaos_recovery":
            raise ValueError("RECOVERY_DB_USER must be exactly eaos_recovery")
        if self.db_password is None or not self.db_password.get_secret_value():
            raise ValueError("RECOVERY_DB_PASSWORD is required for the recovery worker")
        return self

    @property
    def database_url(self) -> str:
        password = quote_plus(self.db_password.get_secret_value())
        user = quote_plus(self.db_user)
        return (
            f"postgresql+asyncpg://{user}:{password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


@lru_cache
def get_app_settings() -> AppSettings:
    return AppSettings()


def get_recovery_settings() -> RecoverySettings:
    """Load the dedicated worker identity; never fall back to API settings."""
    return RecoverySettings()


def _read_migration_env_file(env_file: Path) -> dict[str, str]:
    """Read the protected migration env file with a strict key allowlist.

    The parser never prints values. Any missing, unreadable, malformed, or
    non-allowlisted key fails closed.
    """

    if not env_file.is_file():
        raise ValueError("Protected migration configuration file is missing")

    try:
        lines = env_file.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise ValueError("Protected migration configuration file is unreadable") from exc

    values: dict[str, str] = {}
    for line_number, raw_line in enumerate(lines, start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise ValueError(f"Malformed migration configuration at line {line_number}")
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if key not in _MIGRATION_ALLOWED_KEYS:
            raise ValueError(
                f"Migration configuration key is not allowlisted at line {line_number}: {key}"
            )
        if key in values:
            raise ValueError(f"Duplicate migration configuration key at line {line_number}: {key}")
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        if not value:
            raise ValueError(f"Empty migration configuration value at line {line_number}: {key}")
        values[key] = value

    missing = sorted(_MIGRATION_REQUIRED_KEYS.difference(values))
    if missing:
        raise ValueError(
            "Protected migration configuration is missing required keys: " + ", ".join(missing)
        )
    return values


def get_migration_settings(env_file: Path | None = None) -> MigrationSettings:
    """Load MigrationSettings only from the protected migration file.

    No repository-root .env fallback exists. The optional explicit path is a
    test/integration seam; production callers use the protected default.
    """

    source = Path(env_file) if env_file is not None else PROTECTED_MIGRATION_ENV_FILE
    values = _read_migration_env_file(source)
    return MigrationSettings(
        postgres_host=values["POSTGRES_HOST"],
        postgres_port=values["POSTGRES_PORT"],
        postgres_db=values["POSTGRES_DB"],
        postgres_user=values["POSTGRES_USER"],
        postgres_password=values["POSTGRES_PASSWORD"],
    )


@dataclass(frozen=True, slots=True)
class TestTargetSettings:
    """Validated, credential-free target for the disposable PostgreSQL run."""

    run_id: str
    run_suffix: str
    host: str
    port: int
    database: str


@dataclass(frozen=True, slots=True)
class TestRuntimeSettings:
    """Runtime-role connection settings; password is SecretStr."""

    target: TestTargetSettings
    user: str
    password: SecretStr


@dataclass(frozen=True, slots=True)
class TestMigrationSettings:
    """Migration-role connection settings; password is SecretStr."""

    target: TestTargetSettings
    user: str
    password: SecretStr
    marker: str


def _test_environment() -> dict[str, str]:
    values = {key: value for key, value in os.environ.items() if key.startswith(_TEST_ENV_PREFIX)}
    unknown = sorted(set(values).difference(_TEST_ENV_ALLOWED))
    if unknown:
        raise ValueError("Unknown PostgreSQL test environment variable(s): " + ", ".join(unknown))
    return values


def _required_test_value(values: dict[str, str], key: str) -> str:
    value = values.get(key)
    if value is None or not value.strip():
        raise ValueError(f"{key} is required for the PostgreSQL test harness")
    return value.strip()


def _test_target(values: dict[str, str]) -> TestTargetSettings:
    if values.get("EAOS_TEST_DB_MARKER") != TEST_DB_MARKER:
        raise ValueError("EAOS_TEST_DB_MARKER is missing or invalid")

    raw_run_id = _required_test_value(values, "EAOS_TEST_RUN_ID")
    try:
        run_id = UUID(raw_run_id)
    except ValueError as exc:
        raise ValueError("EAOS_TEST_RUN_ID must be a UUID") from exc
    suffix = run_id.hex

    host = _required_test_value(values, "EAOS_TEST_DATABASE_HOST")
    if host != "postgres":
        raise ValueError("EAOS_TEST_DATABASE_HOST must be exactly postgres")

    raw_port = _required_test_value(values, "EAOS_TEST_DATABASE_PORT")
    try:
        port = int(raw_port)
    except ValueError as exc:
        raise ValueError("EAOS_TEST_DATABASE_PORT must be an integer") from exc
    if port != 5432:
        raise ValueError("EAOS_TEST_DATABASE_PORT must be 5432")

    database = _required_test_value(values, "EAOS_TEST_DATABASE_NAME")
    expected_database = f"eaos_test_{suffix}"
    if database != expected_database:
        raise ValueError("EAOS_TEST_DATABASE_NAME does not match the run ID")
    if not _TEST_RUN_SUFFIX.fullmatch(suffix):
        raise ValueError("EAOS_TEST_RUN_ID has an invalid suffix")

    return TestTargetSettings(
        run_id=str(run_id),
        run_suffix=suffix,
        host=host,
        port=port,
        database=database,
    )


def _secret_file(path_value: str, label: str) -> SecretStr:
    path = Path(path_value)
    if not path.is_file():
        raise ValueError(f"{label} password file is missing")
    try:
        value = path.read_text(encoding="utf-8").rstrip("\r\n")
    except OSError as exc:
        raise ValueError(f"{label} password file is unreadable") from exc
    if not value:
        raise ValueError(f"{label} password file is empty")
    return SecretStr(value)


def get_test_target_settings() -> TestTargetSettings:
    values = _test_environment()
    if not values:
        raise ValueError("PostgreSQL test harness environment is absent")
    return _test_target(values)


def get_test_runtime_settings() -> TestRuntimeSettings:
    values = _test_environment()
    target = _test_target(values)
    runtime_user = _required_test_value(values, "EAOS_TEST_RUNTIME_USER")
    if runtime_user != "eaos_app":
        raise ValueError("EAOS_TEST_RUNTIME_USER must be exactly eaos_app")
    password = _secret_file(
        _required_test_value(values, "EAOS_TEST_RUNTIME_PASSWORD_FILE"),
        "Runtime",
    )
    return TestRuntimeSettings(target=target, user=runtime_user, password=password)


def get_test_migration_settings() -> TestMigrationSettings:
    values = _test_environment()
    target = _test_target(values)
    marker = values.get("EAOS_TEST_MIGRATION_MARKER")
    if marker != TEST_MIGRATION_MARKER:
        raise ValueError("EAOS_TEST_MIGRATION_MARKER is missing or invalid")
    migration_user = _required_test_value(values, "EAOS_TEST_MIGRATION_USER")
    expected_user = f"eaos_test_migration_{target.run_suffix}"
    if migration_user != expected_user:
        raise ValueError("EAOS_TEST_MIGRATION_USER does not match the run ID")
    password = _secret_file(
        _required_test_value(values, "EAOS_TEST_MIGRATION_PASSWORD_FILE"),
        "Migration",
    )
    return TestMigrationSettings(
        target=target,
        user=migration_user,
        password=password,
        marker=marker,
    )


def get_test_migration_settings_if_present() -> TestMigrationSettings | None:
    values = _test_environment()
    if not values:
        return None
    if "EAOS_TEST_MIGRATION_MARKER" not in values:
        raise ValueError("EAOS_TEST_* variables are present without EAOS_TEST_MIGRATION_MARKER")
    return get_test_migration_settings()


def get_migration_settings_for_alembic() -> MigrationSettings | TestMigrationSettings:
    """Select the test-only path only when an explicit test marker is present."""

    test_settings = get_test_migration_settings_if_present()
    if test_settings is not None:
        return test_settings
    return get_migration_settings()
