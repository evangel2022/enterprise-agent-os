from __future__ import annotations

import uuid
from typing import Annotated

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.api.deps import get_tenant_context, require_permission
from app.core.errors import AppError, register_exception_handlers
from app.core.rbac import (
    PERMISSION_DEFINITIONS,
    ROLE_PERMISSIONS,
    AuthorizationService,
    Permission,
    PermissionRegistry,
)
from app.core.tenancy import TenantContext
from app.domain.models import MembershipRole


def _context(role: MembershipRole) -> TenantContext:
    return TenantContext(
        user_id=uuid.UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"),
        tenant_id=uuid.UUID("11111111-1111-1111-1111-111111111111"),
        membership_id=uuid.UUID("aaaaaaaa-0000-0000-0000-000000000001"),
        role=role,
    )


EXPECTED = {
    MembershipRole.OWNER: frozenset(Permission),
    MembershipRole.ADMIN: frozenset(
        {
            Permission.AGENT_READ,
            Permission.AGENT_CREATE,
            Permission.AGENT_UPDATE,
            Permission.AGENT_ACTIVATE,
            Permission.AGENT_DISABLE,
            Permission.AGENT_ARCHIVE,
            Permission.AGENT_RESTORE,
            Permission.AGENT_EXECUTE,
            Permission.AUDIT_READ,
            Permission.MEMBER_READ,
            Permission.MEMBER_MANAGE,
        }
    ),
    MembershipRole.OPERATOR: frozenset(
        {
            Permission.AGENT_READ,
            Permission.AGENT_CREATE,
            Permission.AGENT_UPDATE,
            Permission.AGENT_EXECUTE,
        }
    ),
    MembershipRole.AUDITOR: frozenset(
        {Permission.AGENT_READ, Permission.AUDIT_READ, Permission.MEMBER_READ}
    ),
    MembershipRole.VIEWER: frozenset({Permission.AGENT_READ}),
}


def test_all_twelve_permissions_are_registered() -> None:
    assert len(Permission) == 12
    assert set(Permission) == set(PERMISSION_DEFINITIONS)
    assert {permission.value for permission in Permission} == {
        "agent:read",
        "agent:create",
        "agent:update",
        "agent:activate",
        "agent:disable",
        "agent:archive",
        "agent:restore",
        "agent:execute",
        "audit:read",
        "member:read",
        "member:manage",
        "tenant:settings:manage",
    }


def test_all_five_roles_are_registered() -> None:
    assert set(ROLE_PERMISSIONS) == set(MembershipRole)
    assert len(ROLE_PERMISSIONS) == 5


@pytest.mark.parametrize("role", list(MembershipRole))
def test_role_matrix_is_exact(role: MembershipRole) -> None:
    assert PermissionRegistry.permissions_for_role(role) == EXPECTED[role]
    for permission in Permission:
        assert PermissionRegistry.is_allowed(role, permission) == (permission in EXPECTED[role])


def test_permission_descriptions_and_roles_are_centralized() -> None:
    for permission in Permission:
        definition = PERMISSION_DEFINITIONS[permission]
        assert definition.permission is permission
        assert definition.description
        assert definition.roles == {
            role for role, permissions in EXPECTED.items() if permission in permissions
        }
        assert PermissionRegistry.roles_for_permission(permission) == definition.roles


@pytest.mark.parametrize(
    "permission",
    [
        None,
        "",
        " ",
        "agent:read ",
        "AGENT:READ",
        "Agent:Read",
        "unknown:read",
        "agent.read",
        123,
    ],
)
def test_unknown_or_malformed_permissions_are_denied(permission: object) -> None:
    assert PermissionRegistry.resolve_permission(permission) is None
    assert PermissionRegistry.is_allowed(MembershipRole.OWNER, permission) is False
    assert AuthorizationService.has_permission(_context(MembershipRole.OWNER), permission) is False


@pytest.mark.parametrize("role", [None, "", "member", "owner ", "OWNER", "superuser", 1])
def test_unknown_roles_are_denied(role: object) -> None:
    assert PermissionRegistry.resolve_role(role) is None
    assert PermissionRegistry.is_allowed(role, Permission.AGENT_READ) is False
    assert PermissionRegistry.permissions_for_role(role) == frozenset()


def test_registry_mappings_are_immutable() -> None:
    with pytest.raises(TypeError):
        ROLE_PERMISSIONS[MembershipRole.OWNER] = frozenset()  # type: ignore[index]
    with pytest.raises(TypeError):
        PERMISSION_DEFINITIONS[Permission.AGENT_READ] = None  # type: ignore[index]
    with pytest.raises(AttributeError):
        ROLE_PERMISSIONS[MembershipRole.VIEWER].add(Permission.AGENT_CREATE)  # type: ignore[attr-defined]


def test_owner_can_execute_all_registered_permissions() -> None:
    context = _context(MembershipRole.OWNER)
    for permission in Permission:
        AuthorizationService.authorize(context, permission)


def test_admin_cannot_manage_tenant_settings() -> None:
    context = _context(MembershipRole.ADMIN)
    AuthorizationService.authorize(context, Permission.AGENT_ARCHIVE)
    with pytest.raises(AppError) as exc_info:
        AuthorizationService.authorize(context, Permission.TENANT_SETTINGS_MANAGE)
    assert exc_info.value.status_code == 403
    assert exc_info.value.code == "permission_denied"


@pytest.mark.parametrize(
    "permission",
    [
        Permission.AGENT_ACTIVATE,
        Permission.AGENT_DISABLE,
        Permission.AGENT_ARCHIVE,
        Permission.AGENT_RESTORE,
    ],
)
def test_operator_cannot_manage_lifecycle(permission: Permission) -> None:
    context = _context(MembershipRole.OPERATOR)
    with pytest.raises(AppError):
        AuthorizationService.authorize(context, permission)


@pytest.mark.parametrize(
    ("role", "allowed"),
    [
        (MembershipRole.OWNER, True),
        (MembershipRole.ADMIN, True),
        (MembershipRole.OPERATOR, False),
        (MembershipRole.AUDITOR, False),
        (MembershipRole.VIEWER, False),
    ],
)
def test_agent_activate_role_matrix(role: MembershipRole, allowed: bool) -> None:
    context = _context(role)
    if allowed:
        AuthorizationService.authorize(context, Permission.AGENT_ACTIVATE)
    else:
        with pytest.raises(AppError) as exc_info:
            AuthorizationService.authorize(context, Permission.AGENT_ACTIVATE)
        assert exc_info.value.status_code == 403
        assert exc_info.value.code == "permission_denied"


def test_auditor_cannot_update_agents_but_can_read_audit() -> None:
    context = _context(MembershipRole.AUDITOR)
    with pytest.raises(AppError):
        AuthorizationService.authorize(context, Permission.AGENT_UPDATE)
    AuthorizationService.authorize(context, Permission.AUDIT_READ)


def test_viewer_only_reads_agents() -> None:
    context = _context(MembershipRole.VIEWER)
    AuthorizationService.authorize(context, Permission.AGENT_READ)
    for permission in Permission:
        if permission is Permission.AGENT_READ:
            continue
        with pytest.raises(AppError):
            AuthorizationService.authorize(context, permission)


def test_missing_context_is_denied() -> None:
    with pytest.raises(AppError) as exc_info:
        AuthorizationService.authorize(None, Permission.AGENT_READ)
    assert exc_info.value.status_code == 403
    assert exc_info.value.code == "permission_denied"

    assert AuthorizationService.has_permission(None, Permission.AGENT_READ) is False
    assert AuthorizationService.permissions_for_context(None) == frozenset()


def test_unknown_context_role_is_denied() -> None:
    context = _context(MembershipRole.OWNER)
    forged = TenantContext(
        user_id=context.user_id,
        tenant_id=context.tenant_id,
        membership_id=context.membership_id,
        role="superuser",  # type: ignore[arg-type]
    )
    with pytest.raises(AppError):
        AuthorizationService.authorize(forged, Permission.AGENT_READ)


def _rbac_app(context: TenantContext | None) -> FastAPI:
    app = FastAPI()
    register_exception_handlers(app)
    app.dependency_overrides[get_tenant_context] = lambda: context

    @app.get("/read")
    async def read_agent(
        ctx: Annotated[TenantContext, Depends(require_permission(Permission.AGENT_READ))],
    ) -> dict[str, str]:
        return {"role": ctx.role.value}

    @app.get("/settings")
    async def settings(
        ctx: Annotated[
            TenantContext,
            Depends(require_permission(Permission.TENANT_SETTINGS_MANAGE)),
        ],
    ) -> dict[str, str]:
        return {"role": ctx.role.value}

    @app.get("/unknown")
    async def unknown(
        ctx: Annotated[TenantContext, Depends(require_permission("unknown:read"))],
    ) -> dict[str, str]:
        return {"role": ctx.role.value}

    @app.get("/empty")
    async def empty(
        ctx: Annotated[TenantContext, Depends(require_permission(""))],
    ) -> dict[str, str]:
        return {"role": ctx.role.value}

    @app.get("/none")
    async def none(
        ctx: Annotated[TenantContext, Depends(require_permission(None))],
    ) -> dict[str, str]:
        return {"role": ctx.role.value}

    @app.get("/create")
    async def create(
        ctx: Annotated[
            TenantContext,
            Depends(require_permission(Permission.AGENT_CREATE)),
        ],
    ) -> dict[str, str]:
        side_effects.append("created")
        return {"role": ctx.role.value}

    @app.get("/activate")
    async def activate(
        ctx: Annotated[
            TenantContext,
            Depends(require_permission(Permission.AGENT_ACTIVATE)),
        ],
    ) -> dict[str, str]:
        return {"role": ctx.role.value}

    return app


side_effects: list[str] = []


def test_permission_dependency_allows_owner_and_denies_viewer_write() -> None:
    side_effects.clear()
    with TestClient(_rbac_app(_context(MembershipRole.OWNER))) as client:
        assert client.get("/create").status_code == 200
    assert side_effects == ["created"]

    side_effects.clear()
    with TestClient(_rbac_app(_context(MembershipRole.VIEWER))) as client:
        response = client.get("/create")
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "permission_denied"
    assert side_effects == []


def test_permission_dependency_denies_unknown_and_empty_permission() -> None:
    for path in ("/unknown", "/empty", "/none"):
        with TestClient(_rbac_app(_context(MembershipRole.OWNER))) as client:
            response = client.get(path)
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "permission_denied"


def test_permission_dependency_denies_missing_context() -> None:
    with TestClient(_rbac_app(None)) as client:
        response = client.get("/read")
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "permission_denied"


def test_client_role_and_user_fields_do_not_change_authorization() -> None:
    with TestClient(_rbac_app(_context(MembershipRole.VIEWER))) as client:
        response = client.get(
            "/read",
            headers={"X-Role": "owner", "X-User-ID": str(uuid.uuid4())},
            params={"role": "owner", "user_id": str(uuid.uuid4())},
        )
    assert response.status_code == 200
    assert response.json() == {"role": "viewer"}

    with TestClient(_rbac_app(_context(MembershipRole.VIEWER))) as client:
        response = client.get(
            "/read",
            headers={"X-Role": "owner"},
            params={"role": "owner", "user_id": "forged"},
        )
    assert response.json() == {"role": "viewer"}

    with TestClient(_rbac_app(_context(MembershipRole.VIEWER))) as client:
        response = client.get(
            "/activate",
            headers={"X-Role": "owner", "X-Permissions": "agent:activate"},
            params={"role": "owner", "permission": "agent:activate"},
        )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "permission_denied"
