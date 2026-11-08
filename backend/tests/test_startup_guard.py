from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app import main as app_main
from app.core.database_security import RuntimeRoleCheckError
from app.main import app


def test_lifespan_aborts_when_runtime_role_guard_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    async def _fail(*args: object, **kwargs: object) -> None:
        raise RuntimeRoleCheckError("deliberate guard failure")

    monkeypatch.setattr(app_main, "verify_runtime_database_role", _fail)

    with pytest.raises(RuntimeRoleCheckError):
        with TestClient(app):
            pass
