#!/usr/bin/env python
"""Stage 6.0 real Keycloak/PostgreSQL tenant-discovery verification.

Uses real Keycloak-signed JWTs, the real API as eaos_app, and a disposable
database. No production data is touched.
"""

from __future__ import annotations

import asyncio
import os
from urllib.parse import quote_plus
from uuid import UUID

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

PRIMARY = "stage60-primary"
NO_MEMBER = "stage60-nomember"
OTHER = "stage60-other"
PRIMARY_ID = UUID("c1000000-0000-0000-0000-000000000001")
NO_MEMBER_ID = UUID("c1000000-0000-0000-0000-000000000002")
OTHER_ID = UUID("c1000000-0000-0000-0000-000000000003")
TENANT_A = UUID("c2000000-0000-0000-0000-000000000001")
TENANT_B = UUID("c2000000-0000-0000-0000-000000000002")
TENANT_SUSPENDED_MEMBERSHIP = UUID("c2000000-0000-0000-0000-000000000003")
TENANT_REVOKED_MEMBERSHIP = UUID("c2000000-0000-0000-0000-000000000004")
TENANT_SUSPENDED = UUID("c2000000-0000-0000-0000-000000000005")
TENANT_OTHER = UUID("c2000000-0000-0000-0000-000000000006")
PASS = 0
FAILURES: list[str] = []


def check(name: str, condition: bool) -> None:
    global PASS
    if condition:
        PASS += 1
        print(f"PASS {name}")
    else:
        FAILURES.append(name)
        print(f"FAIL {name}")


async def admin_token(kc: httpx.AsyncClient, base: str, user: str, password: str) -> str:
    response = await kc.post(
        f"{base}/realms/master/protocol/openid-connect/token",
        data={
            "grant_type": "password",
            "client_id": "admin-cli",
            "username": user,
            "password": password,
        },
    )
    response.raise_for_status()
    return str(response.json()["access_token"])


async def ensure_user(
    kc: httpx.AsyncClient,
    *,
    base: str,
    realm: str,
    admin_headers: dict[str, str],
    username: str,
    password: str,
) -> str:
    lookup = await kc.get(
        f"{base}/admin/realms/{realm}/users",
        headers=admin_headers,
        params={"username": username, "exact": "true"},
    )
    lookup.raise_for_status()
    users = lookup.json()
    if not users:
        create = await kc.post(
            f"{base}/admin/realms/{realm}/users",
            headers=admin_headers,
            json={
                "username": username,
                "enabled": True,
                "email": f"{username}@example.invalid",
                "firstName": "Stage",
                "lastName": "SixZero",
                "emailVerified": True,
            },
        )
        create.raise_for_status()
        users = (
            await kc.get(
                f"{base}/admin/realms/{realm}/users",
                headers=admin_headers,
                params={"username": username, "exact": "true"},
            )
        ).json()
    if len(users) != 1:
        raise RuntimeError("Keycloak user lookup was not unique")
    user_id = str(users[0]["id"])
    reset = await kc.put(
        f"{base}/admin/realms/{realm}/users/{user_id}/reset-password",
        headers=admin_headers,
        json={"type": "password", "value": password, "temporary": False},
    )
    reset.raise_for_status()
    return user_id


async def token(
    kc: httpx.AsyncClient,
    *,
    issuer: str,
    client: str,
    username: str,
    password: str,
) -> str:
    response = await kc.post(
        f"{issuer}/protocol/openid-connect/token",
        data={
            "grant_type": "password",
            "client_id": client,
            "username": username,
            "password": password,
            "scope": "openid",
        },
    )
    response.raise_for_status()
    value = response.json().get("access_token")
    if not isinstance(value, str) or not value:
        raise RuntimeError("Keycloak did not return an access token")
    return value


async def seed(
    admin: async_sessionmaker[AsyncSession],
    subjects: dict[str, str],
    *,
    issuer: str,
) -> None:
    async with admin() as session:
        async with session.begin():
            await session.execute(
                text(
                    """
                    INSERT INTO users
                      (id,email,display_name,is_active,oidc_issuer,oidc_subject)
                    VALUES
                      (:primary,
                       'stage60-primary@example.invalid',
                       'Stage 6 Primary',
                       true,
                       :issuer,
                       :primary_subject),
                      (:nomember,
                       'stage60-nomember@example.invalid',
                       'Stage 6 No Member',
                       true,
                       :issuer,
                       :nomember_subject),
                      (:other,
                       'stage60-other@example.invalid',
                       'Stage 6 Other',
                       true,
                       :issuer,
                       :other_subject)
                    """
                ),
                {
                    "primary": PRIMARY_ID,
                    "nomember": NO_MEMBER_ID,
                    "other": OTHER_ID,
                    "issuer": issuer,
                    "primary_subject": subjects[PRIMARY],
                    "nomember_subject": subjects[NO_MEMBER],
                    "other_subject": subjects[OTHER],
                },
            )
            await session.execute(
                text(
                    """
                    INSERT INTO tenants (id,slug,name,status)
                    VALUES
                      (:a,'stage60-a','A Tenant','active'),
                      (:b,'stage60-b','B Tenant','active'),
                      (:sm,'stage60-sm','Suspended Membership','active'),
                      (:rm,'stage60-rm','Revoked Membership','active'),
                      (:st,'stage60-st','Suspended Tenant','suspended'),
                      (:other,'stage60-other','Other User Tenant','active')
                    """
                ),
                {
                    "a": TENANT_A,
                    "b": TENANT_B,
                    "sm": TENANT_SUSPENDED_MEMBERSHIP,
                    "rm": TENANT_REVOKED_MEMBERSHIP,
                    "st": TENANT_SUSPENDED,
                    "other": TENANT_OTHER,
                },
            )
            await session.execute(
                text(
                    """
                    INSERT INTO tenant_memberships (id,tenant_id,user_id,role,status,revoked_at)
                    VALUES
                      (gen_random_uuid(),:a,:primary,'owner','active',NULL),
                      (gen_random_uuid(),:b,:primary,'viewer','active',NULL),
                      (gen_random_uuid(),:sm,:primary,'operator','suspended',NULL),
                      (gen_random_uuid(),:rm,:primary,'auditor','revoked',now()),
                      (gen_random_uuid(),:st,:primary,'owner','active',NULL),
                      (gen_random_uuid(),:other,:other_user,'owner','active',NULL)
                    """
                ),
                {
                    "a": TENANT_A,
                    "b": TENANT_B,
                    "sm": TENANT_SUSPENDED_MEMBERSHIP,
                    "rm": TENANT_REVOKED_MEMBERSHIP,
                    "st": TENANT_SUSPENDED,
                    "other": TENANT_OTHER,
                    "primary": PRIMARY_ID,
                    "other_user": OTHER_ID,
                },
            )


async def main() -> int:
    database = os.environ["STAGE60_DB"]
    admin_password = os.environ["STAGE60_ADMIN_PASSWORD"]
    app_password = os.environ["STAGE60_APP_PASSWORD"]
    api_base = os.environ["STAGE60_API_BASE"].rstrip("/")
    kc_base = os.environ["STAGE60_KEYCLOAK_BASE"].rstrip("/")
    realm = os.environ["STAGE60_KEYCLOAK_REALM"]
    direct_client = os.environ["STAGE60_DIRECT_CLIENT"]
    test_password = os.environ["STAGE60_TEST_PASSWORD"]
    admin_user = os.environ["STAGE60_KEYCLOAK_ADMIN_USER"]
    admin_kc_password = os.environ["STAGE60_KEYCLOAK_ADMIN_PASSWORD"]
    issuer = os.environ["STAGE60_ISSUER"]

    admin_engine = create_async_engine(
        f"postgresql+asyncpg://eaos:{quote_plus(admin_password)}@127.0.0.1:5432/{database}"
    )
    app_engine = create_async_engine(
        f"postgresql+asyncpg://eaos_app:{quote_plus(app_password)}@127.0.0.1:5432/{database}"
    )
    admin = async_sessionmaker(admin_engine, expire_on_commit=False)
    api_client = httpx.AsyncClient(timeout=30, follow_redirects=False)
    try:
        async with httpx.AsyncClient(timeout=30, follow_redirects=False) as kc:
            discovery = await kc.get(f"{kc_base}/realms/{realm}/.well-known/openid-configuration")
            discovery.raise_for_status()
            check("real Keycloak discovery", discovery.json().get("issuer") == issuer)
            admin_token_value = await admin_token(kc, kc_base, admin_user, admin_kc_password)
            admin_headers = {"Authorization": f"Bearer {admin_token_value}"}
            subjects = {
                name: await ensure_user(
                    kc,
                    base=kc_base,
                    realm=realm,
                    admin_headers=admin_headers,
                    username=name,
                    password=test_password,
                )
                for name in (PRIMARY, NO_MEMBER, OTHER)
            }
            await seed(admin, subjects, issuer=issuer)
            tokens = {
                name: await token(
                    kc,
                    issuer=issuer,
                    client=direct_client,
                    username=name,
                    password=test_password,
                )
                for name in (PRIMARY, NO_MEMBER, OTHER)
            }
            check("real JWTs issued for discovery identities", len(tokens) == 3)

        health = await api_client.get(f"{api_base}/api/v1/health")
        check("API health 200", health.status_code == 200)

        unauth = await api_client.get(f"{api_base}/api/v1/me/tenants")
        check("unauthenticated discovery 401", unauth.status_code == 401)

        # No X-Tenant-ID is required. A supplied one must be ignored.
        no_header = await api_client.get(
            f"{api_base}/api/v1/me/tenants",
            headers={"Authorization": f"Bearer {tokens[PRIMARY]}"},
        )
        check("discovery works with no X-Tenant-ID", no_header.status_code == 200)
        check(
            "no-header discovery returns the same active memberships",
            [item["tenant_slug"] for item in no_header.json()["data"]["items"]]
            == ["stage60-a", "stage60-b"],
        )
        response = await api_client.get(
            f"{api_base}/api/v1/me/tenants",
            headers={
                "Authorization": f"Bearer {tokens[PRIMARY]}",
                "X-Tenant-ID": str(TENANT_B),
            },
        )
        check("discovery 200 with no tenant requirement", response.status_code == 200)
        payload = response.json()
        items = payload["data"]["items"]
        check(
            "only active memberships/tenants are returned",
            [item["tenant_slug"] for item in items] == ["stage60-a", "stage60-b"],
        )
        check(
            "roles are local membership roles",
            [item["role"] for item in items] == ["owner", "viewer"],
        )
        check(
            "response uses existing envelope",
            isinstance(payload.get("meta", {}).get("request_id"), str)
            and "request_id" not in payload,
        )
        serialized = str(payload)
        check(
            "no sensitive identity or token fields",
            not any(
                token in serialized
                for token in ("email", "oidc_issuer", "oidc_subject", "access_token", "claims")
            ),
        )
        check(
            "no suspended/revoked/tenant rows",
            {item["tenant_slug"] for item in items}.isdisjoint(
                {"stage60-sm", "stage60-rm", "stage60-st", "stage60-other"}
            ),
        )

        forged = await api_client.get(
            f"{api_base}/api/v1/me/tenants?user_id={OTHER_ID}&role=owner&issuer=https://evil.example",
            headers={"Authorization": f"Bearer {tokens[PRIMARY]}"},
        )
        check("forged query parameters are ignored", forged.status_code == 200)
        check(
            "forged query cannot enumerate other tenants",
            [item["tenant_slug"] for item in forged.json()["data"]["items"]]
            == ["stage60-a", "stage60-b"],
        )

        no_member = await api_client.get(
            f"{api_base}/api/v1/me/tenants",
            headers={"Authorization": f"Bearer {tokens[NO_MEMBER]}"},
        )
        check(
            "no-membership user receives empty list",
            no_member.status_code == 200 and no_member.json()["data"] == {"items": []},
        )

        other = await api_client.get(
            f"{api_base}/api/v1/me/tenants",
            headers={"Authorization": f"Bearer {tokens[OTHER]}"},
        )
        check(
            "other user sees only own tenant",
            other.status_code == 200
            and [item["tenant_slug"] for item in other.json()["data"]["items"]]
            == ["stage60-other"],
        )

        # Real RLS direct check: only the user GUC is set; no tenant GUC.
        async with app_engine.connect() as connection:
            async with connection.begin():
                await connection.execute(
                    text("SELECT set_config('eaos.user_id', :user_id, true)"),
                    {"user_id": str(PRIMARY_ID)},
                )
                rows = (
                    (
                        await connection.execute(
                            text(
                                "SELECT t.slug FROM tenants t "
                                "JOIN tenant_memberships m ON m.tenant_id=t.id "
                                "WHERE m.user_id=:user_id ORDER BY t.slug"
                            ),
                            {"user_id": PRIMARY_ID},
                        )
                    )
                    .scalars()
                    .all()
                )
        check(
            "direct eaos_app RLS discovery sees only A/B",
            list(rows) == ["stage60-a", "stage60-b"],
        )

        openapi = await api_client.get(f"{api_base}/openapi.json")
        check(
            "OpenAPI includes /me/tenants",
            openapi.status_code == 200 and "/api/v1/me/tenants" in openapi.json().get("paths", {}),
        )

        print(f"TOTAL_PASS={PASS} TOTAL_FAIL={len(FAILURES)}")
        if FAILURES:
            print("FAILURES=" + ",".join(FAILURES))
            return 1
        print("ALL STAGE 6.0 TENANT DISCOVERY TESTS PASSED")
        return 0
    finally:
        await api_client.aclose()
        await admin_engine.dispose()
        await app_engine.dispose()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
