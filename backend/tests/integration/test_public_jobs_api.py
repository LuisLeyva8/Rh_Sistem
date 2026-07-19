from typing import Any

from httpx import AsyncClient

from tests.conftest import TokenFactory
from tests.integration.conftest import FakeIdentityAdmin
from tests.integration.test_vacancies_candidates_api import (
    VACANCY_PAYLOAD,
    Env,
    _auth,
    _setup_env,
)

FAKE_CV = b"%PDF-1.4 fake cv content for tests"


async def _open_public_vacancy(
    client: AsyncClient, env: Env, extra: dict[str, Any] | None = None
) -> str:
    payload = {**VACANCY_PAYLOAD, "is_public": True, "location": "CDMX", **(extra or {})}
    created = await client.post("/api/v1/vacancies", json=payload, headers=_auth(env.admin_token))
    assert created.status_code == 201, created.text
    vacancy_id: str = created.json()["id"]
    opened = await client.patch(
        f"/api/v1/vacancies/{vacancy_id}", json={"status": "open"}, headers=_auth(env.admin_token)
    )
    assert opened.status_code == 200, opened.text
    return vacancy_id


async def _accept_public_applications(
    client: AsyncClient, env: Env, *, published: bool = True
) -> None:
    resp = await client.patch(
        "/api/v1/tenant/public-profile",
        json={"accepts_public_applications": True, "is_published": published},
        headers=_auth(env.admin_token),
    )
    assert resp.status_code == 200, resp.text


async def _apply(client: AsyncClient, vacancy_id: str, *, email: str = "candidato@example.com"):
    return await client.post(
        f"/api/v1/public/jobs/{vacancy_id}/apply",
        data={"full_name": "Juan Pérez", "email": email, "phone": "5512345678", "website": ""},
        files={"file": ("cv.pdf", FAKE_CV, "application/pdf")},
    )


async def test_public_job_board_hides_unpublished_and_closed_vacancies(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity, name="Acme")
    # Vacante normal (no pública): no debe aparecer.
    created = await client.post(
        "/api/v1/vacancies", json=VACANCY_PAYLOAD, headers=_auth(env.admin_token)
    )
    assert created.status_code == 201

    listing = await client.get("/api/v1/public/jobs")
    assert listing.status_code == 200
    assert listing.json()["total"] == 0

    vacancy_id = await _open_public_vacancy(client, env)
    # Pública + abierta, pero el tenant aún no activó accepts_public_applications.
    listing = await client.get("/api/v1/public/jobs")
    assert listing.json()["total"] == 0

    await _accept_public_applications(client, env)
    listing = await client.get("/api/v1/public/jobs")
    assert listing.status_code == 200
    assert listing.json()["total"] == 1
    assert listing.json()["items"][0]["id"] == vacancy_id
    assert listing.json()["items"][0]["company"]["name"] == "Acme"


async def test_public_job_hides_company_identity_when_not_published(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity, name="Confidential")
    vacancy_id = await _open_public_vacancy(client, env)
    await _accept_public_applications(client, env, published=False)

    detail = await client.get(f"/api/v1/public/jobs/{vacancy_id}")
    assert detail.status_code == 200
    assert detail.json()["company"] is None


async def test_apply_approve_creates_candidate_with_public_board_source(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity, name="Beta")
    vacancy_id = await _open_public_vacancy(client, env)
    await _accept_public_applications(client, env)

    applied = await _apply(client, vacancy_id)
    assert applied.status_code == 201, applied.text

    pending = await client.get(
        f"/api/v1/vacancies/{vacancy_id}/applications", headers=_auth(env.admin_token)
    )
    assert pending.status_code == 200
    assert len(pending.json()) == 1
    application = pending.json()[0]
    assert application["status"] == "pending"
    application_id = application["id"]

    approved = await client.post(
        f"/api/v1/job-applications/{application_id}/approve", headers=_auth(env.admin_token)
    )
    assert approved.status_code == 200, approved.text
    candidate_id = approved.json()["candidate_id"]

    candidate = await client.get(
        f"/api/v1/candidates?vacancy_id={vacancy_id}", headers=_auth(env.admin_token)
    )
    assert candidate.status_code == 200
    items = candidate.json()["items"]
    assert len(items) == 1
    assert items[0]["id"] == candidate_id
    assert items[0]["source"] == "public_board"

    # Ya aprobada: no puede volver a aprobarse/rechazarse.
    again = await client.post(
        f"/api/v1/job-applications/{application_id}/approve", headers=_auth(env.admin_token)
    )
    assert again.status_code == 400


async def test_reject_application(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity, name="Gamma")
    vacancy_id = await _open_public_vacancy(client, env)
    await _accept_public_applications(client, env)
    applied = await _apply(client, vacancy_id)
    assert applied.status_code == 201

    pending = await client.get(
        f"/api/v1/vacancies/{vacancy_id}/applications", headers=_auth(env.admin_token)
    )
    application_id = pending.json()[0]["id"]

    rejected = await client.post(
        f"/api/v1/job-applications/{application_id}/reject",
        json={"reason": "No cumple experiencia mínima"},
        headers=_auth(env.admin_token),
    )
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["status"] == "rejected"
    assert rejected.json()["rejection_reason"] == "No cumple experiencia mínima"


async def test_duplicate_application_is_rejected(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity, name="Delta")
    vacancy_id = await _open_public_vacancy(client, env)
    await _accept_public_applications(client, env)

    first = await _apply(client, vacancy_id, email="repetido@example.com")
    assert first.status_code == 201
    second = await _apply(client, vacancy_id, email="repetido@example.com")
    assert second.status_code == 409


async def test_apply_rejects_closed_or_non_public_vacancy(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity, name="Epsilon")
    await _accept_public_applications(client, env)
    created = await client.post(
        "/api/v1/vacancies", json=VACANCY_PAYLOAD, headers=_auth(env.admin_token)
    )
    vacancy_id = created.json()["id"]
    # Nunca se marcó is_public ni se abrió.
    response = await _apply(client, vacancy_id)
    assert response.status_code == 404


async def test_apply_honeypot_silently_drops_bot_submissions(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity, name="Zeta")
    vacancy_id = await _open_public_vacancy(client, env)
    await _accept_public_applications(client, env)

    response = await client.post(
        f"/api/v1/public/jobs/{vacancy_id}/apply",
        data={
            "full_name": "Bot",
            "email": "bot@example.com",
            "website": "http://spam.example",
        },
        files={"file": ("cv.pdf", FAKE_CV, "application/pdf")},
    )
    assert response.status_code == 201

    pending = await client.get(
        f"/api/v1/vacancies/{vacancy_id}/applications", headers=_auth(env.admin_token)
    )
    assert pending.json() == []


async def test_company_public_profile_sanitizes_html_and_requires_publish(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity, name="Eta")

    updated = await client.patch(
        "/api/v1/tenant/public-profile",
        json={
            "mode": "html",
            "html_content": "<p>Hola</p><script>alert(1)</script>",
            "is_published": True,
        },
        headers=_auth(env.admin_token),
    )
    assert updated.status_code == 200, updated.text
    assert "<script>" not in updated.json()["html_content"]
    assert "<p>Hola</p>" in updated.json()["html_content"]
    slug = updated.json()["slug"]

    page = await client.get(f"/api/v1/public/companies/{slug}")
    assert page.status_code == 200
    assert "<script>" not in page.json()["html_content"]

    hidden = await client.patch(
        "/api/v1/tenant/public-profile",
        json={"is_published": False},
        headers=_auth(env.admin_token),
    )
    assert hidden.status_code == 200
    not_found = await client.get(f"/api/v1/public/companies/{slug}")
    assert not_found.status_code == 404


async def test_applications_are_tenant_isolated(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env_a = await _setup_env(client, make_token, fake_identity, name="TenantA")
    env_b = await _setup_env(client, make_token, fake_identity, name="TenantB")
    vacancy_id = await _open_public_vacancy(client, env_a)
    await _accept_public_applications(client, env_a)
    applied = await _apply(client, vacancy_id)
    assert applied.status_code == 201

    # tenant_admin de otro tenant no ve las postulaciones de env_a.
    cross = await client.get(
        f"/api/v1/vacancies/{vacancy_id}/applications", headers=_auth(env_b.admin_token)
    )
    assert cross.status_code == 404


async def test_tenant_wide_application_list_merges_across_vacancies(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity, name="Theta")
    await _accept_public_applications(client, env)
    vacancy_a = await _open_public_vacancy(client, env, {"title": "Puesto A"})
    vacancy_b = await _open_public_vacancy(client, env, {"title": "Puesto B"})
    await _apply(client, vacancy_a, email="a@example.com")
    await _apply(client, vacancy_b, email="b@example.com")

    all_pending = await client.get(
        "/api/v1/job-applications", params={"status": "pending"}, headers=_auth(env.admin_token)
    )
    assert all_pending.status_code == 200, all_pending.text
    assert all_pending.json()["total"] == 2
    vacancy_ids = {item["vacancy_id"] for item in all_pending.json()["items"]}
    assert vacancy_ids == {vacancy_a, vacancy_b}

    scoped = await client.get(
        "/api/v1/job-applications",
        params={"status": "pending", "vacancy_id": vacancy_a},
        headers=_auth(env.admin_token),
    )
    assert scoped.json()["total"] == 1
    assert scoped.json()["items"][0]["vacancy_id"] == vacancy_a
