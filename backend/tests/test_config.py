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
