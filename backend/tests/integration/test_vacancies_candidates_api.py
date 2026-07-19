from typing import Any

from httpx import AsyncClient

from tests.conftest import TokenFactory
from tests.integration.conftest import (
    FakeIdentityAdmin,
    extract_verification_token,
    latest_message_sender,
)


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _verify_email(client: AsyncClient, email: str) -> None:
    """Los usuarios de alta (RH/interviewer/tenant_admin) quedan pendientes
    de validación: para usarlos como actor en pruebas hay que canjear el
    enlace que recibieron, igual que en el flujo real."""
    token = extract_verification_token(latest_message_sender(), email)
    response = await client.post("/api/v1/users/verify-email", json={"token": token})
    assert response.status_code == 200, response.text


VACANCY_PAYLOAD: dict[str, Any] = {
    "title": "Backend Developer",
    "area": "Tecnología",
    "department": "Ingeniería",
    "description": "Desarrollo de APIs con Python",
    "contract_type": "permanent",
    "work_mode": "remote",
    "seniority": "senior",
    "technologies": ["python", "fastapi", "postgresql"],
}


class Env:
    """Tenant con su admin y un usuario RH, con tokens cuyo `sub` coincide
    con el keycloak_sub registrado en BD (requisito de CurrentAppUser)."""

    def __init__(
        self,
        tenant_id: str,
        admin_token: str,
        admin_id: str,
        rh_token: str,
        rh_id: str,
    ) -> None:
        self.tenant_id = tenant_id
        self.admin_token = admin_token
        self.admin_id = admin_id
        self.rh_token = rh_token
        self.rh_id = rh_id


async def _setup_env(
    client: AsyncClient,
    make_token: TokenFactory,
    fake_identity: FakeIdentityAdmin,
    name: str = "Acme",
) -> Env:
    super_token = make_token(roles=["super_admin"])
    plan = await client.post(
        "/api/v1/admin/plans", json={"name": f"Plan {name}"}, headers=_auth(super_token)
    )
    assert plan.status_code == 201, plan.text
    tenant = await client.post(
        "/api/v1/admin/tenants",
        json={"name": name, "plan_id": plan.json()["id"]},
        headers=_auth(super_token),
    )
    assert tenant.status_code == 201, tenant.text
    tenant_id = tenant.json()["id"]

    admin = await client.post(
        f"/api/v1/admin/tenants/{tenant_id}/admins",
        json={
            "email": f"admin@{name.lower()}.mx",
            "full_name": "Admin Uno",
            "temporary_password": "Secret123!",
        },
        headers=_auth(super_token),
    )
    assert admin.status_code == 201, admin.text
    admin_sub = fake_identity.created[-1]["id"]
    admin_email = f"admin@{name.lower()}.mx"
    await _verify_email(client, admin_email)
    admin_token = make_token(roles=["tenant_admin"], tenant_id=tenant_id, sub=admin_sub)

    rh = await client.post(
        "/api/v1/users",
        json={
            "email": f"rh@{name.lower()}.mx",
            "full_name": "RH Uno",
            "role": "rh",
            "temporary_password": "Secret123!",
        },
        headers=_auth(admin_token),
    )
    assert rh.status_code == 201, rh.text
    rh_sub = fake_identity.created[-1]["id"]
    await _verify_email(client, f"rh@{name.lower()}.mx")
    rh_token = make_token(roles=["rh"], tenant_id=tenant_id, sub=rh_sub)

    return Env(tenant_id, admin_token, admin.json()["id"], rh_token, rh.json()["id"])


async def _open_vacancy(client: AsyncClient, env: Env) -> str:
    created = await client.post(
        "/api/v1/vacancies", json=VACANCY_PAYLOAD, headers=_auth(env.admin_token)
    )
    assert created.status_code == 201, created.text
    vacancy_id: str = created.json()["id"]
    opened = await client.patch(
        f"/api/v1/vacancies/{vacancy_id}", json={"status": "open"}, headers=_auth(env.admin_token)
    )
    assert opened.status_code == 200
    return vacancy_id


async def test_tenant_admin_creates_vacancy_rh_needs_permission(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity)

    # RH sin permiso fino → 403
    denied = await client.post(
        "/api/v1/vacancies", json=VACANCY_PAYLOAD, headers=_auth(env.rh_token)
    )
    assert denied.status_code == 403

    # tenant_admin otorga can_create_vacancies → RH ya puede crear
    granted = await client.patch(
        f"/api/v1/users/{env.rh_id}",
        json={"permissions": {"can_create_vacancies": True}},
        headers=_auth(env.admin_token),
    )
    assert granted.status_code == 200
    allowed = await client.post(
        "/api/v1/vacancies", json=VACANCY_PAYLOAD, headers=_auth(env.rh_token)
    )
    assert allowed.status_code == 201
    assert allowed.json()["status"] == "draft"


async def test_vacancy_patch_is_tenant_admin_only(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    vacancy_id = await _open_vacancy(client, env)

    response = await client.patch(
        f"/api/v1/vacancies/{vacancy_id}", json={"status": "closed"}, headers=_auth(env.rh_token)
    )

    assert response.status_code == 403


async def test_register_candidate_requires_open_vacancy(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    draft = await client.post(
        "/api/v1/vacancies", json=VACANCY_PAYLOAD, headers=_auth(env.admin_token)
    )
    draft_id = draft.json()["id"]

    response = await client.post(
        "/api/v1/candidates",
        json={"vacancy_id": draft_id, "full_name": "Carla Candidata", "email": "carla@mail.com"},
        headers=_auth(env.rh_token),
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "domain_error"


async def test_candidate_lifecycle_with_history(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    vacancy_id = await _open_vacancy(client, env)

    created = await client.post(
        "/api/v1/candidates",
        json={"vacancy_id": vacancy_id, "full_name": "Carla Candidata", "email": "carla@mail.com"},
        headers=_auth(env.rh_token),
    )
    assert created.status_code == 201, created.text
    candidate_id = created.json()["id"]
    assert created.json()["state"] == "new"

    # Duplicado en la misma vacante → 409
    duplicate = await client.post(
        "/api/v1/candidates",
        json={"vacancy_id": vacancy_id, "full_name": "Carla Candidata", "email": "carla@mail.com"},
        headers=_auth(env.rh_token),
    )
    assert duplicate.status_code == 409

    # Avance por el embudo (saltando examen técnico) hasta contratación.
    for state in ("invited", "psychometric_pending", "psychometric_done", "hr_interview",
                  "job_offer", "hired"):
        response = await client.post(
            f"/api/v1/candidates/{candidate_id}/transition",
            json={"to_state": state},
            headers=_auth(env.rh_token),
        )
        assert response.status_code == 200, f"{state}: {response.text}"

    # Estado terminal: no admite más transiciones.
    final = await client.post(
        f"/api/v1/candidates/{candidate_id}/transition",
        json={"to_state": "rejected"},
        headers=_auth(env.rh_token),
    )
    assert final.status_code == 400

    history = await client.get(
        f"/api/v1/candidates/{candidate_id}/history", headers=_auth(env.rh_token)
    )
    entries = history.json()
    assert len(entries) == 7  # registro + 6 transiciones
    assert entries[0]["from_state"] is None
    assert entries[-1]["to_state"] == "hired"
    assert all(e["changed_by"] is not None for e in entries)


async def test_backward_transition_rejected_via_api(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    vacancy_id = await _open_vacancy(client, env)
    created = await client.post(
        "/api/v1/candidates",
        json={"vacancy_id": vacancy_id, "full_name": "Beto Back", "email": "beto@mail.com"},
        headers=_auth(env.rh_token),
    )
    candidate_id = created.json()["id"]
    await client.post(
        f"/api/v1/candidates/{candidate_id}/transition",
        json={"to_state": "hr_interview"},
        headers=_auth(env.rh_token),
    )

    backward = await client.post(
        f"/api/v1/candidates/{candidate_id}/transition",
        json={"to_state": "invited"},
        headers=_auth(env.rh_token),
    )

    assert backward.status_code == 400
    assert backward.json()["error"]["details"]["reason"] == "backward moves not allowed"


async def test_candidate_tenant_isolation(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env_a = await _setup_env(client, make_token, fake_identity, "EmpresaA")
    env_b = await _setup_env(client, make_token, fake_identity, "EmpresaB")
    vacancy_a = await _open_vacancy(client, env_a)
    created = await client.post(
        "/api/v1/candidates",
        json={"vacancy_id": vacancy_a, "full_name": "Ana Aislada", "email": "ana@mail.com"},
        headers=_auth(env_a.rh_token),
    )
    candidate_id = created.json()["id"]

    listing_b = await client.get("/api/v1/candidates", headers=_auth(env_b.rh_token))
    assert listing_b.status_code == 200, listing_b.text
    assert listing_b.json()["total"] == 0

    cross_get = await client.get(
        f"/api/v1/candidates/{candidate_id}", headers=_auth(env_b.rh_token)
    )
    assert cross_get.status_code == 404


async def test_candidate_notes(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    vacancy_id = await _open_vacancy(client, env)
    created = await client.post(
        "/api/v1/candidates",
        json={"vacancy_id": vacancy_id, "full_name": "Nora Nota", "email": "nora@mail.com"},
        headers=_auth(env.rh_token),
    )
    candidate_id = created.json()["id"]

    note = await client.post(
        f"/api/v1/candidates/{candidate_id}/notes",
        json={"body": "Buena actitud en la llamada inicial"},
        headers=_auth(env.rh_token),
    )
    assert note.status_code == 201

    notes = await client.get(
        f"/api/v1/candidates/{candidate_id}/notes", headers=_auth(env.rh_token)
    )
    assert len(notes.json()) == 1
    assert notes.json()[0]["body"] == "Buena actitud en la llamada inicial"


async def test_interviewer_cannot_access_candidates(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    interviewer_token = make_token(roles=["interviewer"], tenant_id=env.tenant_id)

    response = await client.get("/api/v1/candidates", headers=_auth(interviewer_token))

    assert response.status_code == 403
