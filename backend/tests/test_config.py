from __future__ import annotations

from pydantic import SecretStr, ValidationError
from pytest import MonkeyPatch, raises

import app.main as api_main
from app.core.config import AppSettings, MigrationSettings


def test_app_settings_do_not_load_root_env() -> None:
    assert AppSettings.model_config.get("env_file") is None
    assert "postgres_password" not in AppSettings.model_fields
    assert "postgres_user" not in AppSettings.model_fields
    assert "migration_database_url" not in dir(AppSettings)


def test_app_settings_read_process_environment(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setenv("APP_DB_USER", "eaos_app")
    monkeypatch.setenv("APP_DB_PASSWORD", "process-only-password")
    monkeypatch.setenv("POSTGRES_DB", "process-db")
    settings = AppSettings()

    assert settings.app_db_user == "eaos_app"
    assert settings.database_url.startswith("postgresql+asyncpg://eaos_app:")
    assert settings.postgres_db == "process-db"


def test_api_import_does_not_import_migration_settings() -> None:
    assert "MigrationSettings" not in vars(api_main)
    assert "get_migration_settings" not in vars(api_main)


def test_migration_settings_do_not_read_process_environment(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setenv("POSTGRES_USER", "env-owner")
    monkeypatch.setenv("POSTGRES_PASSWORD", "env-password")
    monkeypatch.setenv("POSTGRES_DB", "env-db")
    settings = MigrationSettings()

    assert settings.postgres_user == "eaos"
    assert settings.postgres_db == "enterprise_agent_os"
    assert settings.postgres_password is None
    with raises(ValueError, match="POSTGRES_PASSWORD"):
        _ = settings.migration_database_url


def test_runtime_database_password_has_no_default(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.delenv("APP_DB_PASSWORD", raising=False)
    settings = AppSettings(_env_file=None)

    with raises(ValueError, match="APP_DB_PASSWORD"):
        _ = settings.database_url


def test_database_url_uses_runtime_app_credentials() -> None:
    settings = AppSettings(
        _env_file=None,
        app_db_user="eaos_app",
        app_db_password=SecretStr("p@ss word/with:chars"),
        postgres_host="db.internal",
        postgres_port=6543,
        postgres_db="agent_os",
    )

    assert settings.database_url == (
        "postgresql+asyncpg://eaos_app:p%40ss+word%2Fwith%3Achars@db.internal:6543/agent_os"
    )
    assert "p@ss" not in repr(settings)
    assert "postgres_password" not in AppSettings.model_fields
    assert "migration_database_url" not in dir(settings)


def test_migration_settings_use_separate_owner_credentials() -> None:
    settings = MigrationSettings(
        postgres_user="eaos",
        postgres_password=SecretStr("migration-only-password"),
        postgres_host="db.internal",
        postgres_port=6543,
        postgres_db="agent_os",
    )

    assert settings.migration_database_url == (
        "postgresql+asyncpg://eaos:migration-only-password@db.internal:6543/agent_os"
    )
    assert not hasattr(settings, "app_db_password")
    assert "migration-only-password" not in repr(settings)


def test_migration_password_is_required_only_for_migration_url(
    monkeypatch: MonkeyPatch,
) -> None:
    monkeypatch.delenv("POSTGRES_PASSWORD", raising=False)
    settings = MigrationSettings()

    with raises(ValueError, match="POSTGRES_PASSWORD"):
        _ = settings.migration_database_url


def test_app_state_settings_have_no_migration_credentials(client) -> None:
    settings = client.app.state.settings

    assert "postgres_password" not in AppSettings.model_fields
    assert not hasattr(settings, "migration_database_url")
    assert "postgres_password" not in settings.model_dump()


def test_cors_origins_are_trimmed_and_ignore_empty_entries(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setenv(
        "API_CORS_ORIGINS",
        " http://localhost:5173 , http://127.0.0.1:5173 , ",
    )
    settings = AppSettings()

    assert settings.cors_origins == [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]


def test_opa_url_must_use_http(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setenv("OPA_URL", "ftp://localhost:8181")

    with raises(ValidationError):
        AppSettings()


def test_oidc_is_disabled_when_absent(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.delenv("OIDC_ISSUER_URL", raising=False)
    monkeypatch.delenv("OIDC_AUDIENCE", raising=False)
    monkeypatch.delenv("OIDC_JWKS_URL", raising=False)
    settings = AppSettings(_env_file=None)

    assert settings.oidc_configured is False
    assert settings.oidc_algorithms == ("RS256",)


def test_partial_oidc_configuration_fails_closed(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.delenv("OIDC_AUDIENCE", raising=False)
    monkeypatch.delenv("OIDC_JWKS_URL", raising=False)
    with raises(ValidationError):
        AppSettings(
            _env_file=None,
            oidc_issuer_url="http://localhost:8180/realms/enterprise-agent-os-test",
        )


def test_oidc_production_requires_https() -> None:
    with raises(ValidationError):
        AppSettings(
            _env_file=None,
            environment="production",
            oidc_issuer_url="http://idp.example/realms/app",
            oidc_audience="app-api",
            oidc_jwks_url="http://idp.example/realms/app/protocol/openid-connect/certs",
        )


def test_oidc_production_rejects_unrelated_jwks_origin() -> None:
    with raises(ValidationError):
        AppSettings(
            _env_file=None,
            environment="production",
            oidc_issuer_url="https://idp.example/realms/app",
            oidc_audience="app-api",
            oidc_jwks_url="https://unrelated.example/jwks",
        )


def test_oidc_local_container_service_may_differ_from_browser_issuer() -> None:
    settings = AppSettings(
        _env_file=None,
        environment="development",
        oidc_issuer_url="http://localhost:8180/realms/enterprise-agent-os-test",
        oidc_audience="enterprise-agent-os-api",
        oidc_jwks_url=(
            "http://keycloak:8080/realms/enterprise-agent-os-test/protocol/openid-connect/certs"
        ),
    )

    assert settings.oidc_configured is True


def test_oidc_rejects_none_and_symmetric_algorithms() -> None:
    for algorithms in ("none", "HS256", "RS256,HS256"):
        with raises(ValidationError):
            AppSettings(
                _env_file=None,
                oidc_issuer_url="http://localhost:8180/realms/app",
                oidc_audience="app-api",
                oidc_jwks_url=("http://localhost:8180/realms/app/protocol/openid-connect/certs"),
                oidc_allowed_algorithms=algorithms,
            )
