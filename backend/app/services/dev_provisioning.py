from __future__ import annotations

import argparse
import asyncio
import json
import re
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_migration_settings
from app.domain.models import (
    MembershipRole,
    MembershipStatus,
    Tenant,
    TenantStatus,
    User,
)
from app.repositories.sqlalchemy_repositories import (
    SqlAlchemyMembershipRepository,
    SqlAlchemyTenantRepository,
    SqlAlchemyUserRepository,
)
from app.services.tenancy import TenancyService

_ALLOWED_ENVIRONMENTS: frozenset[str] = frozenset({"development", "test"})
_TENANT_SLUG = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,78}[a-z0-9])?$")


class DevProvisioningError(Exception):
    """A dev-only provisioning request was rejected or cannot be completed."""


@dataclass(frozen=True, slots=True)
class DevProvisioningResult:
    user_id: UUID
    tenant_id: UUID
    membership_id: UUID
    role: MembershipRole
    user_reused: bool
    tenant_reused: bool
    membership_reused: bool


class DevProvisioningService:
    """Explicit, dev-only provisioning using existing repositories and TenancyService.

    This is deliberately not an HTTP service. It never registers a route, never
    runs automatically, and refuses every environment other than development/test.
    """

    def __init__(
        self,
        session: AsyncSession,
        *,
        environment: str,
        expected_issuer: str,
        confirmed: bool,
    ) -> None:
        if environment not in _ALLOWED_ENVIRONMENTS:
            raise DevProvisioningError(
                "Dev provisioning is allowed only in development or test environments."
            )
        if not confirmed:
            raise DevProvisioningError("Explicit provisioning confirmation is required.")
        if not expected_issuer.strip():
            raise DevProvisioningError("An expected OIDC issuer is required.")

        self._session = session
        self._expected_issuer = expected_issuer.strip()
        self._users = SqlAlchemyUserRepository(session)
        self._tenants = SqlAlchemyTenantRepository(session)
        self._memberships = SqlAlchemyMembershipRepository(session)

    async def provision(
        self,
        *,
        issuer: str,
        subject: str,
        email: str,
        display_name: str,
        tenant_slug: str,
        tenant_name: str,
        role: MembershipRole | str,
    ) -> DevProvisioningResult:
        normalized_issuer = issuer.strip()
        normalized_subject = subject.strip()
        normalized_email = email.strip().casefold()
        normalized_display_name = display_name.strip()
        normalized_slug = tenant_slug.strip()
        normalized_tenant_name = tenant_name.strip()

        if normalized_issuer != self._expected_issuer:
            raise DevProvisioningError("The OIDC issuer does not match the configured issuer.")
        if not normalized_subject:
            raise DevProvisioningError("The Keycloak subject must not be empty.")
        if not normalized_email or "@" not in normalized_email:
            raise DevProvisioningError("A valid local email is required.")
        if not normalized_display_name:
            raise DevProvisioningError("A local display name is required.")
        if not _TENANT_SLUG.fullmatch(normalized_slug):
            raise DevProvisioningError("The tenant slug is not valid for the local schema.")
        if not normalized_tenant_name:
            raise DevProvisioningError("A tenant name is required.")
        try:
            requested_role = MembershipRole(role)
        except ValueError as exc:
            raise DevProvisioningError("The requested membership role is invalid.") from exc

        user: User | None = None
        tenant: Tenant | None = None
        user_reused = False
        tenant_reused = False

        try:
            user = await self._find_user_by_oidc(
                issuer=normalized_issuer,
                subject=normalized_subject,
            )
            if user is None:
                email_owner = await self._users.get_by_email(normalized_email)
                if email_owner is not None:
                    raise DevProvisioningError(
                        "The requested email belongs to a different local identity."
                    )
                user = User(
                    email=normalized_email,
                    display_name=normalized_display_name,
                    is_active=True,
                    oidc_issuer=normalized_issuer,
                    oidc_subject=normalized_subject,
                )
                await self._users.add(user)
            else:
                user_reused = True
                if not user.is_active:
                    raise DevProvisioningError(
                        "The existing local identity is inactive; it will not be reactivated."
                    )

            tenant = await self._tenants.get_by_slug(normalized_slug)
            if tenant is None:
                tenant = Tenant(
                    slug=normalized_slug,
                    name=normalized_tenant_name,
                    status=TenantStatus.ACTIVE,
                )
                await self._tenants.add(tenant)
            else:
                tenant_reused = True
                if tenant.status is not TenantStatus.ACTIVE:
                    raise DevProvisioningError("The existing dev tenant is not active.")

            existing_membership = await self._memberships.get_for_user_and_tenant(
                user_id=user.id,
                tenant_id=tenant.id,
            )
            if existing_membership is not None:
                if existing_membership.status is not MembershipStatus.ACTIVE:
                    raise DevProvisioningError(
                        "A non-active membership already exists; it will not be revived."
                    )
                return DevProvisioningResult(
                    user_id=user.id,
                    tenant_id=tenant.id,
                    membership_id=existing_membership.id,
                    role=existing_membership.role,
                    user_reused=user_reused,
                    tenant_reused=tenant_reused,
                    membership_reused=True,
                )

            membership = await TenancyService(self._session).add_member(
                tenant_id=tenant.id,
                user_id=user.id,
                role=requested_role,
            )
            return DevProvisioningResult(
                user_id=user.id,
                tenant_id=tenant.id,
                membership_id=membership.id,
                role=membership.role,
                user_reused=user_reused,
                tenant_reused=tenant_reused,
                membership_reused=False,
            )
        except Exception:
            await self._session.rollback()
            raise

    async def _find_user_by_oidc(self, *, issuer: str, subject: str) -> User | None:
        result = await self._session.execute(
            select(User)
            .where(
                User.oidc_issuer == issuer,
                User.oidc_subject == subject,
            )
            .limit(2)
        )
        users = list(result.scalars().all())
        if len(users) > 1:
            raise DevProvisioningError("Multiple local users match the OIDC identity.")
        return users[0] if users else None


def _result_payload(result: DevProvisioningResult) -> dict[str, object]:
    return {
        "user_id": str(result.user_id),
        "tenant_id": str(result.tenant_id),
        "membership_id": str(result.membership_id),
        "role": result.role.value,
        "user_reused": result.user_reused,
        "tenant_reused": result.tenant_reused,
        "membership_reused": result.membership_reused,
    }


async def _run_cli(args: argparse.Namespace) -> int:
    if args.environment not in _ALLOWED_ENVIRONMENTS:
        raise DevProvisioningError(
            "Dev provisioning is allowed only in development or test environments."
        )
    if not args.confirm:
        raise DevProvisioningError("Explicit --confirm is required.")

    migration_settings = get_migration_settings()
    engine = create_async_engine(
        migration_settings.migration_database_url,
        pool_pre_ping=True,
    )
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with session_factory() as session:
            service = DevProvisioningService(
                session,
                environment=args.environment,
                expected_issuer=args.expected_issuer,
                confirmed=args.confirm,
            )
            result = await service.provision(
                issuer=args.issuer,
                subject=args.subject,
                email=args.email,
                display_name=args.display_name,
                tenant_slug=args.tenant_slug,
                tenant_name=args.tenant_name,
                role=args.role,
            )
            print(json.dumps(_result_payload(result), separators=(",", ":")))
    finally:
        await engine.dispose()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Dev-only EAOS identity provisioning")
    parser.add_argument("--environment", required=True)
    parser.add_argument("--expected-issuer", required=True)
    parser.add_argument("--issuer", required=True)
    parser.add_argument("--subject", required=True)
    parser.add_argument("--email", required=True)
    parser.add_argument("--display-name", required=True)
    parser.add_argument("--tenant-slug", required=True)
    parser.add_argument("--tenant-name", required=True)
    parser.add_argument("--role", required=True)
    parser.add_argument("--confirm", action="store_true")
    args = parser.parse_args()

    try:
        return asyncio.run(_run_cli(args))
    except DevProvisioningError as exc:
        print(f"PROVISIONING_REJECTED: {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
