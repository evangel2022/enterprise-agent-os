from __future__ import annotations

import os
from pathlib import Path
from uuid import UUID

import pytest

from app.core.config import (
    TEST_DB_MARKER,
    TEST_MIGRATION_MARKER,
    MigrationSettings,
    get_migration_settings_for_alembic,
    get_test_migration_settings,
    get_test_migration_settings_if_present,
    get_test_runtime_settings,
    get_test_target_settings,
)

RUN_ID = UUID("12345678-1234-5678-1234-567812345678")
SUFFIX = RUN_ID.hex


@pytest.fixture(autouse=True)
def _clear_test_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in list(os.environ):
        if key.startswith("EAOS_TEST_"):
            monkeypatch.delenv(key, raising=False)


def _write_secret(path: Path, value: str) -> Path:
    path.write_text(value, encoding="utf-8")
    return path


def _set_valid_environment(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    *,
    runtime_password: str = "runtime-secret",
    migration_password: str = "migration-secret",
) -> None:
    runtime_file = _write_secret(tmp_path / "runtime.secret", runtime_password)
    migration_file = _write_secret(tmp_path / "migration.secret", migration_password)
    monkeypatch.setenv("EAOS_TEST_DB_MARKER", TEST_DB_MARKER)
    monkeypatch.setenv("EAOS_TEST_RUN_ID", str(RUN_ID))
    monkeypatch.setenv("EAOS_TEST_DATABASE_HOST", "postgres")
    monkeypatch.setenv("EAOS_TEST_DATABASE_PORT", "5432")
    monkeypatch.setenv("EAOS_TEST_DATABASE_NAME", f"eaos_test_{SUFFIX}")
    monkeypatch.setenv("EAOS_TEST_RUNTIME_USER", "eaos_app")
    monkeypatch.setenv("EAOS_TEST_RUNTIME_PASSWORD_FILE", str(runtime_file))
    monkeypatch.setenv("EAOS_TEST_MIGRATION_USER", f"eaos_test_migration_{SUFFIX}")
    monkeypatch.setenv("EAOS_TEST_MIGRATION_PASSWORD_FILE", str(migration_file))
    monkeypatch.setenv("EAOS_TEST_MIGRATION_MARKER", TEST_MIGRATION_MARKER)


def test_valid_harness_configuration_is_explicit(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _set_valid_environment(monkeypatch, tmp_path)

    target = get_test_target_settings()
    runtime = get_test_runtime_settings()
    migration = get_test_migration_settings_if_present()

    assert target.run_id == str(RUN_ID)
    assert target.database == f"eaos_test_{SUFFIX}"
    assert runtime.user == "eaos_app"
    assert runtime.password.get_secret_value() == "runtime-secret"
    assert migration is not None
    assert migration.user == f"eaos_test_migration_{SUFFIX}"
    assert migration.password.get_secret_value() == "migration-secret"
    assert "runtime-secret" not in repr(runtime)
    assert "migration-secret" not in repr(migration)


def test_missing_test_environment_returns_none() -> None:
    assert get_test_migration_settings_if_present() is None


def test_test_variables_without_migration_marker_fail(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("EAOS_TEST_DB_MARKER", TEST_DB_MARKER)
    monkeypatch.setenv("EAOS_TEST_RUN_ID", str(RUN_ID))

    with pytest.raises(ValueError, match="without EAOS_TEST_MIGRATION_MARKER"):
        get_test_migration_settings_if_present()


def test_invalid_migration_marker_fails(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _set_valid_environment(monkeypatch, tmp_path)
    monkeypatch.setenv("EAOS_TEST_MIGRATION_MARKER", "wrong-marker")

    with pytest.raises(ValueError, match="MIGRATION_MARKER"):
        get_test_migration_settings_if_present()


def test_invalid_run_id_fails(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _set_valid_environment(monkeypatch, tmp_path)
    monkeypatch.setenv("EAOS_TEST_RUN_ID", "not-a-uuid")

    with pytest.raises(ValueError, match="RUN_ID must be a UUID"):
        get_test_target_settings()


def test_database_name_must_match_run_id(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _set_valid_environment(monkeypatch, tmp_path)
    monkeypatch.setenv("EAOS_TEST_DATABASE_NAME", "eaos_test_wrong")

    with pytest.raises(ValueError, match="DATABASE_NAME"):
        get_test_target_settings()


def test_host_must_be_internal_postgres(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _set_valid_environment(monkeypatch, tmp_path)
    monkeypatch.setenv("EAOS_TEST_DATABASE_HOST", "localhost")

    with pytest.raises(ValueError, match="HOST must be exactly postgres"):
        get_test_target_settings()


def test_port_must_be_5432(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _set_valid_environment(monkeypatch, tmp_path)
    monkeypatch.setenv("EAOS_TEST_DATABASE_PORT", "5433")

    with pytest.raises(ValueError, match="PORT must be 5432"):
        get_test_target_settings()


def test_migration_role_must_match_run_id(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _set_valid_environment(monkeypatch, tmp_path)
    monkeypatch.setenv("EAOS_TEST_MIGRATION_USER", "eaos_test_migration_wrong")

    with pytest.raises(ValueError, match="MIGRATION_USER"):
        get_test_migration_settings()


def test_runtime_role_must_be_eaos_app(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _set_valid_environment(monkeypatch, tmp_path)
    monkeypatch.setenv("EAOS_TEST_RUNTIME_USER", "eaos_test_runtime_wrong")

    with pytest.raises(ValueError, match="RUNTIME_USER"):
        get_test_runtime_settings()


def test_missing_secret_file_fails(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _set_valid_environment(monkeypatch, tmp_path)
    monkeypatch.setenv("EAOS_TEST_RUNTIME_PASSWORD_FILE", str(tmp_path / "missing"))

    with pytest.raises(ValueError, match="Runtime password file is missing"):
        get_test_runtime_settings()


def test_unreadable_secret_file_fails(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _set_valid_environment(monkeypatch, tmp_path)

    def _denied_read(self: Path, *args: object, **kwargs: object) -> str:
        raise OSError("simulated access denied")

    monkeypatch.setattr(Path, "read_text", _denied_read)

    with pytest.raises(ValueError, match="Runtime password file is unreadable"):
        get_test_runtime_settings()


def test_empty_secret_file_fails(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _set_valid_environment(monkeypatch, tmp_path)
    empty = _write_secret(tmp_path / "empty.secret", "\n")
    monkeypatch.setenv("EAOS_TEST_RUNTIME_PASSWORD_FILE", str(empty))

    with pytest.raises(ValueError, match="Runtime password file is empty"):
        get_test_runtime_settings()


def test_unknown_test_environment_variable_fails(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _set_valid_environment(monkeypatch, tmp_path)
    monkeypatch.setenv("EAOS_TEST_UNKNOWN", "value")

    with pytest.raises(ValueError, match="Unknown PostgreSQL test environment"):
        get_test_migration_settings_if_present()


def test_production_selector_rejects_test_variables_without_marker(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _set_valid_environment(monkeypatch, tmp_path)
    monkeypatch.delenv("EAOS_TEST_MIGRATION_MARKER")

    with pytest.raises(ValueError, match="without EAOS_TEST_MIGRATION_MARKER"):
        get_migration_settings_for_alembic()


def test_valid_test_selector_does_not_read_protected_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _set_valid_environment(monkeypatch, tmp_path)
    monkeypatch.setattr(
        "app.core.config.PROTECTED_MIGRATION_ENV_FILE",
        tmp_path / "protected-does-not-exist.env",
    )

    settings = get_migration_settings_for_alembic()

    assert not isinstance(settings, MigrationSettings)
    assert settings.target.database == f"eaos_test_{SUFFIX}"
    assert settings.user == f"eaos_test_migration_{SUFFIX}"


def test_migration_settings_do_not_read_process_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("POSTGRES_USER", "environment-owner")
    monkeypatch.setenv("POSTGRES_PASSWORD", "environment-password")
    monkeypatch.setenv("POSTGRES_DB", "environment-db")

    settings = MigrationSettings()

    assert settings.postgres_user == "eaos"
    assert settings.postgres_db == "enterprise_agent_os"
    assert settings.postgres_password is None
    with pytest.raises(ValueError, match="POSTGRES_PASSWORD"):
        _ = settings.migration_database_url
