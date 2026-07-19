from typing import Any

from httpx import AsyncClient

from tests.conftest import TokenFactory
from tests.integration.conftest import (
    FakeIdentityAdmin,
    FakeStorage,
    extract_verification_token,
    latest_message_sender,
)


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _create_plan_and_tenant(
    client: AsyncClient, admin_token: str, tenant_name: str = "Acme Corp"
) -> dict[str, Any]:
    plan_response = await client.post(
        "/api/v1/admin/plans",
        json={"name": f"Plan {tenant_name}", "limits": {"max_users": 10}},
        headers=_auth(admin_token),
    )
    assert plan_response.status_code == 201, plan_response.text
    tenant_response = await client.post(
        "/api/v1/admin/tenants",
        json={"name": tenant_name, "plan_id": plan_response.json()["id"]},
        headers=_auth(admin_token),
    )
    assert tenant_response.status_code == 201, tenant_response.text
    return dict(tenant_response.json())


async def test_super_admin_creates_plan_tenant_and_admin(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    admin_token = make_token(roles=["super_admin"])
    tenant = await _create_plan_and_tenant(client, admin_token)

    response = await client.post(
        f"/api/v1/admin/tenants/{tenant['id']}/admins",
        json={
            "email": "admin@acme.com",
            "full_name": "Ana Admin",
            "temporary_password": "Secret123!",
        },
        headers=_auth(admin_token),
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["role"] == "tenant_admin"
    assert body["tenant_id"] == tenant["id"]
    assert len(fake_identity.created) == 1
    assert fake_identity.created[0]["realm_role"] == "tenant_admin"


async def test_rh_cannot_access_platform_admin(
    client: AsyncClient, make_token: TokenFactory
) -> None:
    token = make_token(roles=["rh"], tenant_id="00000000-0000-0000-0000-000000000001")

    response = await client.post(
        "/api/v1/admin/tenants",
        json={"name": "Hack Corp", "plan_id": "00000000-0000-0000-0000-000000000099"},
        headers=_auth(token),
    )

    assert response.status_code == 403


async def test_tenant_admin_creates_rh_user_and_lists_it(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    super_token = make_token(roles=["super_admin"])
    tenant = await _create_plan_and_tenant(client, super_token)
    admin_token = make_token(roles=["tenant_admin"], tenant_id=tenant["id"])

    create_response = await client.post(
        "/api/v1/users",
        json={
            "email": "reclutador@acme.com",
            "full_name": "Rosa Reclutadora",
            "role": "rh",
            "temporary_password": "Secret123!",
        },
        headers=_auth(admin_token),
    )
    assert create_response.status_code == 201, create_response.text
    assert create_response.json()["role"] == "rh"
    assert fake_identity.created[-1]["tenant_id"] is not None

    list_response = await client.get("/api/v1/users", headers=_auth(admin_token))
    assert list_response.status_code == 200
    body = list_response.json()
    assert body["total"] == 1
    assert body["items"][0]["email"] == "reclutador@acme.com"


async def test_rh_can_list_interviewer_options_but_not_full_user_list(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    super_token = make_token(roles=["super_admin"])
    tenant = await _create_plan_and_tenant(client, super_token)
    admin_token = make_token(roles=["tenant_admin"], tenant_id=tenant["id"])
    rh_token = make_token(roles=["rh"], tenant_id=tenant["id"])

    for email, role in (
        ("rh2@acme.com", "rh"),
        ("ivan@acme.com", "interviewer"),
    ):
        created = await client.post(
            "/api/v1/users",
            json={
                "email": email,
                "full_name": "Persona Prueba",
                "role": role,
                "temporary_password": "Secret123!",
            },
            headers=_auth(admin_token),
        )
        assert created.status_code == 201, created.text
        token = extract_verification_token(latest_message_sender(), email)
        verified = await client.post("/api/v1/users/verify-email", json={"token": token})
        assert verified.status_code == 200, verified.text

    # RH no puede listar el CRUD completo de usuarios (solo tenant_admin).
    full_list = await client.get("/api/v1/users", headers=_auth(rh_token))
    assert full_list.status_code == 403

    # Pero sí el selector de entrevistadores (RH + interviewer, sin datos sensibles).
    options = await client.get("/api/v1/users/interviewers", headers=_auth(rh_token))
    assert options.status_code == 200
    roles = {item["role"] for item in options.json()}
    assert roles == {"rh", "interviewer"}
    assert "email" not in options.json()[0]


async def test_tenant_isolation_in_user_listing(
    client: AsyncClient, make_token: TokenFactory
) -> None:
    super_token = make_token(roles=["super_admin"])
    tenant_a = await _create_plan_and_tenant(client, super_token, "Empresa A")
    tenant_b = await _create_plan_and_tenant(client, super_token, "Empresa B")

    admin_a = make_token(roles=["tenant_admin"], tenant_id=tenant_a["id"])
    admin_b = make_token(roles=["tenant_admin"], tenant_id=tenant_b["id"])

    created = await client.post(
        "/api/v1/users",
        json={
            "email": "solo-a@empresa-a.com",
            "full_name": "Usuario De A",
            "role": "rh",
            "temporary_password": "Secret123!",
        },
        headers=_auth(admin_a),
    )
    assert created.status_code == 201

    listing_b = await client.get("/api/v1/users", headers=_auth(admin_b))
    assert listing_b.status_code == 200
    assert listing_b.json()["total"] == 0

    # Acceso directo por id tampoco cruza tenants.
    user_id = created.json()["id"]
    cross_get = await client.get(f"/api/v1/users/{user_id}", headers=_auth(admin_b))
    assert cross_get.status_code == 404


async def test_duplicate_email_returns_conflict_and_rolls_back_keycloak(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    super_token = make_token(roles=["super_admin"])
    tenant = await _create_plan_and_tenant(client, super_token)
    admin_token = make_token(roles=["tenant_admin"], tenant_id=tenant["id"])

    payload = {
        "email": "duplicado@acme.com",
        "full_name": "Primera Vez",
        "role": "rh",
        "temporary_password": "Secret123!",
    }
    first = await client.post("/api/v1/users", json=payload, headers=_auth(admin_token))
    assert first.status_code == 201

    second = await client.post("/api/v1/users", json=payload, headers=_auth(admin_token))
    assert second.status_code == 409
    # La identidad creada en Keycloak para el intento fallido se revierte.
    assert fake_identity.created[-1]["id"] in fake_identity.deleted


async def test_deactivate_user_disables_in_keycloak(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    super_token = make_token(roles=["super_admin"])
    tenant = await _create_plan_and_tenant(client, super_token)
    admin_token = make_token(roles=["tenant_admin"], tenant_id=tenant["id"])

    created = await client.post(
        "/api/v1/users",
        json={
            "email": "baja@acme.com",
            "full_name": "Usuario Baja",
            "role": "rh",
            "temporary_password": "Secret123!",
        },
        headers=_auth(admin_token),
    )
    user_id = created.json()["id"]
    keycloak_id = fake_identity.created[-1]["id"]

    response = await client.delete(f"/api/v1/users/{user_id}", headers=_auth(admin_token))

    assert response.status_code == 200
    assert response.json()["status"] == "inactive"
    assert (keycloak_id, False) in fake_identity.enabled_calls


async def test_tenant_admin_cannot_deactivate_self(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    super_token = make_token(roles=["super_admin"])
    tenant = await _create_plan_and_tenant(client, super_token)

    created_admin = await client.post(
        f"/api/v1/admin/tenants/{tenant['id']}/admins",
        json={
            "email": "self@acme.com",
            "full_name": "Self Admin",
            "temporary_password": "Secret123!",
        },
        headers=_auth(super_token),
    )
    assert created_admin.status_code == 201, created_admin.text
    tenant_admin_id = created_admin.json()["id"]
    tenant_admin_keycloak_sub = fake_identity.created[-1]["id"]
    self_token = make_token(
        roles=["tenant_admin"], tenant_id=tenant["id"], sub=tenant_admin_keycloak_sub
    )

    response = await client.delete(
        f"/api/v1/users/{tenant_admin_id}", headers=_auth(self_token)
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"
    assert "own account" in response.json()["error"]["message"]


async def test_tenant_admin_cannot_manage_other_tenant_admins(
    client: AsyncClient, make_token: TokenFactory
) -> None:
    super_token = make_token(roles=["super_admin"])
    tenant = await _create_plan_and_tenant(client, super_token)
    other_admin = await client.post(
        f"/api/v1/admin/tenants/{tenant['id']}/admins",
        json={
            "email": "admin2@acme.com",
            "full_name": "Otro Admin",
            "temporary_password": "Secret123!",
        },
        headers=_auth(super_token),
    )
    other_admin_id = other_admin.json()["id"]
    admin_token = make_token(roles=["tenant_admin"], tenant_id=tenant["id"])

    response = await client.delete(
        f"/api/v1/users/{other_admin_id}", headers=_auth(admin_token)
    )

    assert response.status_code == 403


async def test_only_super_admin_can_reactivate_user_it_deactivated(
    client: AsyncClient, make_token: TokenFactory
) -> None:
    super_token = make_token(roles=["super_admin"])
    tenant = await _create_plan_and_tenant(client, super_token)
    admin_token = make_token(roles=["tenant_admin"], tenant_id=tenant["id"])

    created = await client.post(
        "/api/v1/users",
        json={
            "email": "rh@acme.com",
            "full_name": "Rosa Reclutadora",
            "role": "rh",
            "temporary_password": "Secret123!",
        },
        headers=_auth(admin_token),
    )
    user_id = created.json()["id"]

    deactivated = await client.delete(
        f"/api/v1/admin/tenants/{tenant['id']}/users/{user_id}", headers=_auth(super_token)
    )
    assert deactivated.status_code == 200

    tenant_admin_attempt = await client.patch(
        f"/api/v1/users/{user_id}", json={"status": "active"}, headers=_auth(admin_token)
    )
    assert tenant_admin_attempt.status_code == 403

    super_admin_reactivation = await client.patch(
        f"/api/v1/admin/tenants/{tenant['id']}/users/{user_id}",
        json={"status": "active"},
        headers=_auth(super_token),
    )
    assert super_admin_reactivation.status_code == 200
    assert super_admin_reactivation.json()["status"] == "active"


async def test_tenant_admin_and_super_admin_can_reactivate_user_tenant_admin_deactivated(
    client: AsyncClient, make_token: TokenFactory
) -> None:
    super_token = make_token(roles=["super_admin"])
    tenant = await _create_plan_and_tenant(client, super_token)
    admin_token = make_token(roles=["tenant_admin"], tenant_id=tenant["id"])

    created = await client.post(
        "/api/v1/users",
        json={
            "email": "rh2@acme.com",
            "full_name": "Roberto Reclutador",
            "role": "rh",
            "temporary_password": "Secret123!",
        },
        headers=_auth(admin_token),
    )
    user_id = created.json()["id"]

    deactivated = await client.delete(f"/api/v1/users/{user_id}", headers=_auth(admin_token))
    assert deactivated.status_code == 200

    tenant_admin_reactivation = await client.patch(
        f"/api/v1/users/{user_id}", json={"status": "active"}, headers=_auth(admin_token)
    )
    assert tenant_admin_reactivation.status_code == 200
    assert tenant_admin_reactivation.json()["status"] == "active"

    deactivated_again = await client.delete(f"/api/v1/users/{user_id}", headers=_auth(admin_token))
    assert deactivated_again.status_code == 200

    super_admin_reactivation = await client.patch(
        f"/api/v1/admin/tenants/{tenant['id']}/users/{user_id}",
        json={"status": "active"},
        headers=_auth(super_token),
    )
    assert super_admin_reactivation.status_code == 200
    assert super_admin_reactivation.json()["status"] == "active"


async def test_tenant_logo_upload_returns_permanent_public_url(
    client: AsyncClient,
    make_token: TokenFactory,
    fake_storage: FakeStorage,
) -> None:
    """El logo se embebe en <img> (UI y correos) y se reusa por semanas: la
    URL debe ser pública y permanente, no una firma que expira."""
    super_token = make_token(roles=["super_admin"])
    tenant = await _create_plan_and_tenant(client, super_token)

    png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
    response = await client.post(
        f"/api/v1/admin/tenants/{tenant['id']}/logo",
        files={"file": ("logo.png", png_bytes, "image/png")},
        headers=_auth(super_token),
    )
    assert response.status_code == 200, response.text
    logo_url = response.json()["logo_url"]
    assert logo_url == await fake_storage.public_url(
        [k for k in fake_storage.objects][0]
    )
    assert "?" not in logo_url
    assert len(fake_storage.objects) == 1
