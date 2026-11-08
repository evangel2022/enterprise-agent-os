from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from app.core import config
from app.core.config import ENV_FILE, PROTECTED_MIGRATION_ENV_FILE, get_migration_settings

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
API_LAUNCHER = REPOSITORY_ROOT / "scripts" / "lib" / "run-api-allowlisted.ps1"
WINDOWS_ONLY = pytest.mark.skipif(
    sys.platform != "win32", reason="API launcher is PowerShell/Windows"
)


def _write_env(path: Path, lines: list[str]) -> Path:
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _run_api_probe(
    env_file: Path, extra_env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    environment = os.environ.copy()
    if extra_env:
        environment.update(extra_env)
    return subprocess.run(
        [
            "pwsh",
            "-NoProfile",
            "-File",
            str(API_LAUNCHER),
            "-Probe",
            "-EnvFile",
            str(env_file),
        ],
        cwd=REPOSITORY_ROOT,
        env=environment,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
        check=False,
    )


def _valid_api_lines() -> list[str]:
    return [
        "APP_DB_USER=eaos_app",
        "APP_DB_PASSWORD=fake-app-password",
        "POSTGRES_HOST=127.0.0.1",
        "POSTGRES_DB=fake_database",
        "OIDC_ISSUER_URL=http://localhost:8180/realms/fake",
        "OIDC_AUDIENCE=fake-api",
        "OIDC_JWKS_URL=http://localhost:8180/realms/fake/protocol/openid-connect/certs",
    ]


@WINDOWS_ONLY
def test_api_allowlist_accepts_app_keys_and_does_not_expose_owner_keys(tmp_path: Path) -> None:
    env_file = _write_env(tmp_path / "api.env", _valid_api_lines())
    result = _run_api_probe(env_file)

    assert result.returncode == 0, result.stderr
    assert "APP_DB_USER" in result.stdout
    assert "APP_DB_PASSWORD" in result.stdout
    assert "POSTGRES_USER" not in result.stdout
    assert "POSTGRES_PASSWORD" not in result.stdout


@WINDOWS_ONLY
def test_api_rejects_migration_only_keys(tmp_path: Path) -> None:
    env_file = _write_env(
        tmp_path / "api.env",
        [*_valid_api_lines(), "POSTGRES_PASSWORD=fake-owner-password"],
    )
    result = _run_api_probe(env_file)

    assert result.returncode != 0
    assert "fake-owner-password" not in result.stdout
    assert "fake-owner-password" not in result.stderr
    assert "POSTGRES_PASSWORD" in result.stderr


@WINDOWS_ONLY
def test_api_rejects_unknown_keys(tmp_path: Path) -> None:
    env_file = _write_env(
        tmp_path / "api.env",
        [*_valid_api_lines(), "KEYCLOAK_ADMIN_PASSWORD=fake-keycloak-password"],
    )
    result = _run_api_probe(env_file)

    assert result.returncode != 0
    assert "fake-keycloak-password" not in result.stdout
    assert "fake-keycloak-password" not in result.stderr


@WINDOWS_ONLY
def test_api_missing_file_fails_closed(tmp_path: Path) -> None:
    result = _run_api_probe(tmp_path / "does-not-exist.env")

    assert result.returncode != 0
    assert "does not exist" in result.stderr


@WINDOWS_ONLY
def test_api_malformed_file_fails_closed(tmp_path: Path) -> None:
    env_file = _write_env(tmp_path / "api.env", [*_valid_api_lines(), "THIS_IS_NOT_A_KEY_VALUE"])
    result = _run_api_probe(env_file)

    assert result.returncode != 0
    assert "Malformed" in result.stderr


@WINDOWS_ONLY
def test_api_inherited_owner_environment_is_cleared(tmp_path: Path) -> None:
    env_file = _write_env(tmp_path / "api.env", _valid_api_lines())
    result = _run_api_probe(
        env_file,
        extra_env={"POSTGRES_PASSWORD": "inherited-owner-password"},
    )

    assert result.returncode == 0, result.stderr
    assert "inherited-owner-password" not in result.stdout
    assert "inherited-owner-password" not in result.stderr
    assert "POSTGRES_PASSWORD" not in result.stdout


def _migration_lines() -> list[str]:
    return [
        "POSTGRES_HOST=127.0.0.1",
        "POSTGRES_PORT=5432",
        "POSTGRES_DB=fake_migration_db",
        "POSTGRES_USER=eaos",
        "POSTGRES_PASSWORD=fake-migration-password",
    ]


def test_migration_loader_accepts_only_migration_keys(tmp_path: Path) -> None:
    env_file = _write_env(tmp_path / "migration.env", _migration_lines())
    settings = get_migration_settings(env_file=env_file)

    assert settings.postgres_user == "eaos"
    assert settings.postgres_db == "fake_migration_db"
    assert settings.postgres_password is not None


@pytest.mark.parametrize("extra_key", ["APP_DB_PASSWORD", "OIDC_AUDIENCE", "REDIS_URL"])
def test_migration_loader_rejects_api_keys(tmp_path: Path, extra_key: str) -> None:
    env_file = _write_env(
        tmp_path / "migration.env",
        [*_migration_lines(), f"{extra_key}=fake-api-value"],
    )

    with pytest.raises(ValueError, match="not allowlisted"):
        get_migration_settings(env_file=env_file)


def test_migration_missing_file_fails_closed(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="missing"):
        get_migration_settings(env_file=tmp_path / "missing.env")


def test_migration_unreadable_path_fails_closed(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="missing|unreadable"):
        get_migration_settings(env_file=tmp_path)


def test_migration_unreadable_file_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env_file = _write_env(tmp_path / "migration.env", _migration_lines())

    def _denied_read(self: Path, *args: object, **kwargs: object) -> str:
        raise OSError("simulated access denied")

    monkeypatch.setattr(Path, "read_text", _denied_read)

    with pytest.raises(ValueError, match="unreadable"):
        get_migration_settings(env_file=env_file)


def test_migration_malformed_file_fails_closed(tmp_path: Path) -> None:
    env_file = _write_env(
        tmp_path / "migration.env",
        [*_migration_lines(), "THIS_IS_NOT_A_KEY_VALUE"],
    )

    with pytest.raises(ValueError, match="Malformed"):
        get_migration_settings(env_file=env_file)


def test_migration_missing_required_key_fails_closed(tmp_path: Path) -> None:
    env_file = _write_env(
        tmp_path / "migration.env",
        [
            "POSTGRES_HOST=127.0.0.1",
            "POSTGRES_PORT=5432",
            "POSTGRES_DB=fake_migration_db",
            "POSTGRES_USER=eaos",
        ],
    )

    with pytest.raises(ValueError, match="missing required keys"):
        get_migration_settings(env_file=env_file)


def test_migration_default_is_not_root_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env_file = _write_env(tmp_path / "migration.env", _migration_lines())
    monkeypatch.setattr(config, "PROTECTED_MIGRATION_ENV_FILE", env_file)

    settings = get_migration_settings()

    assert settings.postgres_db == "fake_migration_db"
    assert PROTECTED_MIGRATION_ENV_FILE != ENV_FILE
