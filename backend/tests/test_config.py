from __future__ import annotations

from pydantic import SecretStr, ValidationError
from pytest import MonkeyPatch, raises

from app.core.config import Settings


def test_required_database_password_has_no_default(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.delenv("POSTGRES_PASSWORD", raising=False)

    with raises(ValidationError):
        Settings(_env_file=None)


def test_database_url_encodes_credentials() -> None:
    settings = Settings(
        _env_file=None,
        postgres_user="eaos user",
        postgres_password=SecretStr("p@ss word/with:chars"),
        postgres_host="db.internal",
        postgres_port=6543,
        postgres_db="agent_os",
    )

    assert settings.database_url == (
        "postgresql+asyncpg://eaos+user:p%40ss+word%2Fwith%3Achars@db.internal:6543/agent_os"
    )
    assert "p@ss" not in repr(settings)


def test_cors_origins_are_trimmed_and_ignore_empty_entries(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setenv(
        "API_CORS_ORIGINS",
        " http://localhost:5173 , http://127.0.0.1:5173 , ",
    )
    settings = Settings()

    assert settings.cors_origins == [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]


def test_opa_url_must_use_http(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setenv("OPA_URL", "ftp://localhost:8181")

    with raises(ValidationError):
        Settings()


def test_oidc_is_disabled_when_absent() -> None:
    settings = Settings(
        _env_file=None,
        postgres_password=SecretStr("test-only-database-password"),
    )

    assert settings.oidc_configured is False
    assert settings.oidc_algorithms == ("RS256",)


def test_partial_oidc_configuration_fails_closed() -> None:
    with raises(ValidationError):
        Settings(
            _env_file=None,
            postgres_password=SecretStr("test-only-database-password"),
            oidc_issuer_url="http://localhost:8180/realms/enterprise-agent-os-test",
        )


def test_oidc_production_requires_https() -> None:
    with raises(ValidationError):
        Settings(
            _env_file=None,
            postgres_password=SecretStr("test-only-database-password"),
            environment="production",
            oidc_issuer_url="http://idp.example/realms/app",
            oidc_audience="app-api",
            oidc_jwks_url="http://idp.example/realms/app/protocol/openid-connect/certs",
        )


def test_oidc_production_rejects_unrelated_jwks_origin() -> None:
    with raises(ValidationError):
        Settings(
            _env_file=None,
            postgres_password=SecretStr("test-only-database-password"),
            environment="production",
            oidc_issuer_url="https://idp.example/realms/app",
            oidc_audience="app-api",
            oidc_jwks_url="https://unrelated.example/jwks",
        )


def test_oidc_local_container_service_may_differ_from_browser_issuer() -> None:
    settings = Settings(
        _env_file=None,
        postgres_password=SecretStr("test-only-database-password"),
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
            Settings(
                _env_file=None,
                postgres_password=SecretStr("test-only-database-password"),
                oidc_issuer_url="http://localhost:8180/realms/app",
                oidc_audience="app-api",
                oidc_jwks_url=("http://localhost:8180/realms/app/protocol/openid-connect/certs"),
                oidc_allowed_algorithms=algorithms,
            )
