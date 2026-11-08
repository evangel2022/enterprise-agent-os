from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType

from app.core.errors import AppError
from app.core.tenancy import TenantContext
from app.domain.models import MembershipRole


class Permission(StrEnum):
    AGENT_READ = "agent:read"
    AGENT_CREATE = "agent:create"
    AGENT_UPDATE = "agent:update"
    AGENT_ACTIVATE = "agent:activate"
    AGENT_DISABLE = "agent:disable"
    AGENT_ARCHIVE = "agent:archive"
    AGENT_RESTORE = "agent:restore"
    AGENT_EXECUTE = "agent:execute"
    AUDIT_READ = "audit:read"
    MEMBER_READ = "member:read"
    MEMBER_MANAGE = "member:manage"
    TENANT_SETTINGS_MANAGE = "tenant:settings:manage"


_ROLE_PERMISSIONS: dict[MembershipRole, frozenset[Permission]] = {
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
        {
            Permission.AGENT_READ,
            Permission.AUDIT_READ,
            Permission.MEMBER_READ,
        }
    ),
    MembershipRole.VIEWER: frozenset({Permission.AGENT_READ}),
}

ROLE_PERMISSIONS: Mapping[MembershipRole, frozenset[Permission]] = MappingProxyType(
    _ROLE_PERMISSIONS
)

_PERMISSION_DESCRIPTIONS: dict[Permission, str] = {
    Permission.AGENT_READ: "Read Agents in the current tenant.",
    Permission.AGENT_CREATE: "Create an Agent in the current tenant.",
    Permission.AGENT_UPDATE: "Update tenant-scoped Agent metadata.",
    Permission.AGENT_ACTIVATE: "Activate a draft or disabled Agent in the current tenant.",
    Permission.AGENT_DISABLE: "Disable an Agent in the current tenant.",
    Permission.AGENT_ARCHIVE: "Archive an Agent in the current tenant.",
    Permission.AGENT_RESTORE: "Restore an archived Agent in the current tenant.",
    Permission.AGENT_EXECUTE: "Execute an active Agent in the current tenant.",
    Permission.AUDIT_READ: "Read tenant audit evidence.",
    Permission.MEMBER_READ: "Read tenant membership records.",
    Permission.MEMBER_MANAGE: "Manage tenant membership policy; no write API exists yet.",
    Permission.TENANT_SETTINGS_MANAGE: "Manage tenant settings.",
}


@dataclass(frozen=True, slots=True)
class PermissionDefinition:
    permission: Permission
    description: str
    roles: frozenset[MembershipRole]


_PERMISSION_DEFINITIONS: dict[Permission, PermissionDefinition] = {
    permission: PermissionDefinition(
        permission=permission,
        description=_PERMISSION_DESCRIPTIONS[permission],
        roles=frozenset(
            role for role, permissions in ROLE_PERMISSIONS.items() if permission in permissions
        ),
    )
    for permission in Permission
}

PERMISSION_DEFINITIONS: Mapping[Permission, PermissionDefinition] = MappingProxyType(
    _PERMISSION_DEFINITIONS
)

VALID_ROLES = frozenset(MembershipRole)


class PermissionRegistry:
    """Central, immutable RBAC registry.

    Permission strings are matched exactly. Unknown/empty/case-variant values
    are denied; role names are resolved only through MembershipRole. There is no
    request-level mutation or JWT role source.
    """

    @classmethod
    def resolve_permission(cls, value: object) -> Permission | None:
        if not isinstance(value, str) or not value:
            return None
        try:
            return Permission(value)
        except ValueError:
            return None

    @classmethod
    def resolve_role(cls, value: object) -> MembershipRole | None:
        if isinstance(value, MembershipRole):
            return value
        if not isinstance(value, str) or not value:
            return None
        try:
            return MembershipRole(value)
        except ValueError:
            return None

    @classmethod
    def permissions_for_role(
        cls,
        role: MembershipRole | str | None,
    ) -> frozenset[Permission]:
        resolved = cls.resolve_role(role)
        if resolved is None:
            return frozenset()
        return ROLE_PERMISSIONS.get(resolved, frozenset())

    @classmethod
    def roles_for_permission(cls, permission: object) -> frozenset[MembershipRole]:
        resolved = cls.resolve_permission(permission)
        if resolved is None:
            return frozenset()
        return PERMISSION_DEFINITIONS[resolved].roles

    @classmethod
    def is_allowed(cls, role: object, permission: object) -> bool:
        resolved_role = cls.resolve_role(role)
        resolved_permission = cls.resolve_permission(permission)
        if resolved_role is None or resolved_permission is None:
            return False
        return resolved_permission in ROLE_PERMISSIONS.get(resolved_role, frozenset())

    @classmethod
    def describe(cls, permission: object) -> str | None:
        resolved = cls.resolve_permission(permission)
        if resolved is None:
            return None
        return PERMISSION_DEFINITIONS[resolved].description


class AuthorizationService:
    """Authorize a server-owned TenantContext; no identity or DB lookup."""

    @staticmethod
    def authorize(context: TenantContext | None, permission: object) -> None:
        if context is None:
            raise AppError(
                status_code=403,
                code="permission_denied",
                message="The requested operation is not permitted.",
            )
        role = PermissionRegistry.resolve_role(context.role)
        resolved = PermissionRegistry.resolve_permission(permission)
        if role is None or resolved is None:
            raise AppError(
                status_code=403,
                code="permission_denied",
                message="The requested operation is not permitted.",
            )
        if resolved not in ROLE_PERMISSIONS.get(role, frozenset()):
            raise AppError(
                status_code=403,
                code="permission_denied",
                message="The requested operation is not permitted.",
            )

    @staticmethod
    def has_permission(context: TenantContext | None, permission: object) -> bool:
        if context is None:
            return False
        return PermissionRegistry.is_allowed(context.role, permission)

    @staticmethod
    def permissions_for_context(context: TenantContext | None) -> frozenset[Permission]:
        if context is None:
            return frozenset()
        return PermissionRegistry.permissions_for_role(context.role)
