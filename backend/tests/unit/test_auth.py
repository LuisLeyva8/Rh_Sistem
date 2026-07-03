from httpx import AsyncClient

from tests.conftest import TokenFactory

TENANT_ID = "00000000-0000-0000-0000-000000000001"


async def test_me_without_token_returns_401(client: AsyncClient) -> None:
    response = await client.get("/api/v1/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


async def test_me_with_valid_token_returns_identity(
    client: AsyncClient, make_token: TokenFactory
) -> None:
    token = make_token(roles=["rh"], tenant_id=TENANT_ID)

    response = await client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    body = response.json()
    assert body["tenant_id"] == TENANT_ID
    assert body["roles"] == ["rh"]
    assert body["email"] == "test@example.com"


async def test_me_with_expired_token_returns_401(
    client: AsyncClient, make_token: TokenFactory
) -> None:
    token = make_token(roles=["rh"], tenant_id=TENANT_ID, expires_in=-60)

    response = await client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401


async def test_me_ignores_unknown_roles(client: AsyncClient, make_token: TokenFactory) -> None:
    token = make_token(roles=["rh", "offline_access", "uma_authorization"], tenant_id=TENANT_ID)

    response = await client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    assert response.json()["roles"] == ["rh"]


async def test_admin_ping_with_rh_role_returns_403(
    client: AsyncClient, make_token: TokenFactory
) -> None:
    token = make_token(roles=["rh"], tenant_id=TENANT_ID)

    response = await client.get("/api/v1/admin/ping", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


async def test_admin_ping_with_super_admin_returns_200(
    client: AsyncClient, make_token: TokenFactory
) -> None:
    token = make_token(roles=["super_admin"])

    response = await client.get("/api/v1/admin/ping", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "scope": "platform"}


async def test_invalid_tenant_claim_returns_401(
    client: AsyncClient, make_token: TokenFactory
) -> None:
    token = make_token(roles=["rh"], tenant_id="not-a-uuid")

    response = await client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401
