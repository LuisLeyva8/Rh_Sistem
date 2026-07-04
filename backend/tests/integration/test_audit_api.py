"""Auditoría (Fase 11): el middleware registra requests mutantes y el
tenant_admin consulta su bitácora."""
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.modules.audit.models import AuditActorType, AuditLog
from tests.conftest import TokenFactory


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def audit_on(
    monkeypatch: pytest.MonkeyPatch, db_sessionmaker: async_sessionmaker[AsyncSession]
) -> None:
    monkeypatch.setattr(get_settings(), "audit_enabled", True)
    # El middleware escribe con el sessionmaker global; en tests apunta a la BD de prueba.
    monkeypatch.setattr("app.db.session.get_sessionmaker", lambda: db_sessionmaker)


async def test_mutating_request_writes_audit_row(
    client: AsyncClient,
    make_token: TokenFactory,
    db_sessionmaker: async_sessionmaker[AsyncSession],
    audit_on: None,
) -> None:
    token = make_token(roles=["super_admin"])
    response = await client.post(
        "/api/v1/admin/plans",
        json={"name": "Plan Auditado", "limits": {}},
        headers=_auth(token),
    )
    assert response.status_code == 201, response.text

    async with db_sessionmaker() as session:
        rows = list(await session.scalars(select(AuditLog)))
    assert len(rows) == 1
    row = rows[0]
    assert row.method == "POST"
    assert row.path == "/api/v1/admin/plans"
    assert row.status_code == 201
    assert row.actor_type == AuditActorType.USER
    assert row.actor_id == "11111111-1111-1111-1111-111111111111"
    assert row.tenant_id is None  # operación de plataforma


async def test_unauthenticated_request_audited_as_anonymous(
    client: AsyncClient,
    db_sessionmaker: async_sessionmaker[AsyncSession],
    audit_on: None,
) -> None:
    response = await client.post("/api/v1/users", json={})
    assert response.status_code == 401

    async with db_sessionmaker() as session:
        rows = list(await session.scalars(select(AuditLog)))
    assert len(rows) == 1
    assert rows[0].actor_type == AuditActorType.ANONYMOUS
    assert rows[0].actor_id is None


async def test_get_requests_not_audited(
    client: AsyncClient,
    make_token: TokenFactory,
    db_sessionmaker: async_sessionmaker[AsyncSession],
    audit_on: None,
) -> None:
    token = make_token(roles=["super_admin"])
    response = await client.get("/api/v1/admin/plans", headers=_auth(token))
    assert response.status_code == 200

    async with db_sessionmaker() as session:
        rows = list(await session.scalars(select(AuditLog)))
    assert rows == []


async def test_tenant_admin_lists_own_audit_log(
    client: AsyncClient,
    make_token: TokenFactory,
    db_sessionmaker: async_sessionmaker[AsyncSession],
) -> None:
    tenant_id = uuid4()
    other_tenant = uuid4()
    async with db_sessionmaker() as session, session.begin():
        session.add_all(
            [
                AuditLog(
                    tenant_id=tenant_id,
                    actor_type=AuditActorType.USER,
                    actor_id="abc",
                    actor_email="rh@acme.com",
                    method="POST",
                    path="/api/v1/vacancies",
                    status_code=201,
                    ip="1.2.3.4",
                ),
                AuditLog(
                    tenant_id=other_tenant,
                    actor_type=AuditActorType.USER,
                    actor_id="xyz",
                    actor_email="otro@corp.com",
                    method="DELETE",
                    path="/api/v1/users/x",
                    status_code=204,
                    ip="5.6.7.8",
                ),
            ]
        )

    token = make_token(roles=["tenant_admin"], tenant_id=str(tenant_id))
    response = await client.get("/api/v1/audit-log", headers=_auth(token))
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["path"] == "/api/v1/vacancies"
    assert body["items"][0]["tenant_id"] == str(tenant_id)


async def test_rh_cannot_read_audit_log(
    client: AsyncClient, make_token: TokenFactory
) -> None:
    token = make_token(roles=["rh"], tenant_id=str(uuid4()))
    response = await client.get("/api/v1/audit-log", headers=_auth(token))
    assert response.status_code == 403
