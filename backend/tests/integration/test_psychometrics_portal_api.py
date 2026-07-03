from typing import Any

from httpx import AsyncClient

from tests.conftest import TokenFactory
from tests.integration.conftest import FakeIdentityAdmin, FakeStorage
from tests.integration.test_vacancies_candidates_api import (
    VACANCY_PAYLOAD,
    Env,
    _auth,
    _setup_env,
)

TEST_QUESTIONS: list[dict[str, Any]] = [
    {
        "id": 1,
        "text": "¿Cómo reaccionas bajo presión?",
        "options": [
            {"value": "a", "label": "Me bloqueo", "score": 0},
            {"value": "b", "label": "Priorizo y sigo", "score": 10},
        ],
    },
    {
        "id": 2,
        "text": "¿Prefieres trabajar en equipo?",
        "options": [
            {"value": "a", "label": "Nunca", "score": 0},
            {"value": "b", "label": "A veces", "score": 5},
            {"value": "c", "label": "Siempre", "score": 10},
        ],
    },
]

TEST_PAYLOAD: dict[str, Any] = {
    "name": "Perfil bajo presión",
    "description": "Escala de reacción al estrés",
    "instructions": "Responde con honestidad; no hay respuestas correctas.",
    "questions": TEST_QUESTIONS,
}


async def _open_vacancy(client: AsyncClient, env: Env, extra: dict[str, Any] | None = None) -> str:
    payload = {**VACANCY_PAYLOAD, **(extra or {})}
    created = await client.post(
        "/api/v1/vacancies", json=payload, headers=_auth(env.admin_token)
    )
    assert created.status_code == 201, created.text
    vacancy_id: str = created.json()["id"]
    opened = await client.patch(
        f"/api/v1/vacancies/{vacancy_id}", json={"status": "open"}, headers=_auth(env.admin_token)
    )
    assert opened.status_code == 200
    return vacancy_id


async def _register_candidate(
    client: AsyncClient, env: Env, vacancy_id: str, email: str = "carla@mail.com"
) -> str:
    created = await client.post(
        "/api/v1/candidates",
        json={"vacancy_id": vacancy_id, "full_name": "Carla Candidata", "email": email},
        headers=_auth(env.rh_token),
    )
    assert created.status_code == 201, created.text
    candidate_id: str = created.json()["id"]
    return candidate_id


async def _tenant_test(client: AsyncClient, env: Env) -> str:
    created = await client.post(
        "/api/v1/psychometric-tests", json=TEST_PAYLOAD, headers=_auth(env.admin_token)
    )
    assert created.status_code == 201, created.text
    test_id: str = created.json()["id"]
    return test_id


async def _assign_and_exchange(
    client: AsyncClient, env: Env, candidate_id: str, test_id: str
) -> tuple[str, str]:
    """Asigna la prueba y canjea el enlace. Devuelve (result_id, jwt)."""
    assigned = await client.post(
        f"/api/v1/candidates/{candidate_id}/psychometrics",
        json={"test_id": test_id},
        headers=_auth(env.rh_token),
    )
    assert assigned.status_code == 201, assigned.text
    raw_token = assigned.json()["magic_link"].rsplit("/", 1)[1]

    exchanged = await client.post("/api/v1/candidate-portal/exchange", json={"token": raw_token})
    assert exchanged.status_code == 200, exchanged.text
    return assigned.json()["result_id"], exchanged.json()["access_token"]


# --------------------------------------------------------------------- #
# Biblioteca: global vs tenant
# --------------------------------------------------------------------- #


async def test_global_and_tenant_test_library(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env_a = await _setup_env(client, make_token, fake_identity, "EmpresaA")
    env_b = await _setup_env(client, make_token, fake_identity, "EmpresaB")
    super_token = make_token(roles=["super_admin"])

    # Prueba global: la administra la plataforma.
    global_test = await client.post(
        "/api/v1/admin/psychometric-tests",
        json={**TEST_PAYLOAD, "name": "Global DISC"},
        headers=_auth(super_token),
    )
    assert global_test.status_code == 201, global_test.text
    global_id = global_test.json()["id"]
    assert global_test.json()["tenant_id"] is None

    # RH no crea pruebas; tenant_admin sí (personalizada del tenant).
    denied = await client.post(
        "/api/v1/psychometric-tests", json=TEST_PAYLOAD, headers=_auth(env_a.rh_token)
    )
    assert denied.status_code == 403
    own_id = await _tenant_test(client, env_a)

    # Tenant A ve la global + la suya; B solo la global.
    listing_a = await client.get("/api/v1/psychometric-tests", headers=_auth(env_a.rh_token))
    assert listing_a.json()["total"] == 2
    listing_b = await client.get("/api/v1/psychometric-tests", headers=_auth(env_b.rh_token))
    assert listing_b.json()["total"] == 1
    assert listing_b.json()["items"][0]["id"] == global_id

    # La global es de solo lectura para el tenant.
    patch_global = await client.patch(
        f"/api/v1/psychometric-tests/{global_id}",
        json={"name": "Hackeada"},
        headers=_auth(env_a.admin_token),
    )
    assert patch_global.status_code == 400

    # La propia sí se edita; preguntas inválidas → error de dominio.
    patch_own = await client.patch(
        f"/api/v1/psychometric-tests/{own_id}",
        json={"name": "Perfil v2"},
        headers=_auth(env_a.admin_token),
    )
    assert patch_own.status_code == 200
    bad_questions = await client.patch(
        f"/api/v1/psychometric-tests/{own_id}",
        json={"questions": [{"id": 1, "text": "x", "options": [{"value": "a", "label": "A"}]}]},
        headers=_auth(env_a.admin_token),
    )
    assert bad_questions.status_code == 400


# --------------------------------------------------------------------- #
# Flujo completo: asignación → enlace mágico → aplicación
# --------------------------------------------------------------------- #


async def test_magic_link_full_application_flow(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    vacancy_id = await _open_vacancy(client, env)
    candidate_id = await _register_candidate(client, env, vacancy_id)
    test_id = await _tenant_test(client, env)

    assigned = await client.post(
        f"/api/v1/candidates/{candidate_id}/psychometrics",
        json={"test_id": test_id},
        headers=_auth(env.rh_token),
    )
    assert assigned.status_code == 201, assigned.text
    assert "magic_link" in assigned.json()

    # La asignación movió al candidato a psychometric_pending.
    candidate = await client.get(
        f"/api/v1/candidates/{candidate_id}", headers=_auth(env.rh_token)
    )
    assert candidate.json()["state"] == "psychometric_pending"

    # Doble asignación pendiente de la misma prueba → 409.
    duplicate = await client.post(
        f"/api/v1/candidates/{candidate_id}/psychometrics",
        json={"test_id": test_id},
        headers=_auth(env.rh_token),
    )
    assert duplicate.status_code == 409

    # Canje del enlace mágico (endpoint público, sin Keycloak).
    raw_token = assigned.json()["magic_link"].rsplit("/", 1)[1]
    exchanged = await client.post("/api/v1/candidate-portal/exchange", json={"token": raw_token})
    assert exchanged.status_code == 200, exchanged.text
    jwt_token = exchanged.json()["access_token"]
    assert exchanged.json()["candidate_name"] == "Carla Candidata"

    # El candidato ve las preguntas sin puntajes.
    view = await client.get(
        "/api/v1/candidate-portal/psychometric", headers=_auth(jwt_token)
    )
    assert view.status_code == 200, view.text
    assert view.json()["status"] == "pending"
    options = view.json()["questions"][0]["options"]
    assert all("score" not in option for option in options)

    # Respuestas incompletas → error de dominio.
    incomplete = await client.post(
        "/api/v1/candidate-portal/psychometric/answers",
        json={"answers": {"1": "b"}},
        headers=_auth(jwt_token),
    )
    assert incomplete.status_code == 400

    submitted = await client.post(
        "/api/v1/candidate-portal/psychometric/answers",
        json={"answers": {"1": "b", "2": "b"}},
        headers=_auth(jwt_token),
    )
    assert submitted.status_code == 200, submitted.text
    assert submitted.json()["status"] == "completed"

    # Estado psychometric_done con trigger candidate y sin autor humano.
    candidate = await client.get(
        f"/api/v1/candidates/{candidate_id}", headers=_auth(env.rh_token)
    )
    assert candidate.json()["state"] == "psychometric_done"
    history = await client.get(
        f"/api/v1/candidates/{candidate_id}/history", headers=_auth(env.rh_token)
    )
    candidate_entries = [e for e in history.json() if e["trigger"] == "candidate"]
    assert len(candidate_entries) == 1
    assert candidate_entries[0]["changed_by"] is None

    # RH ve el resultado con score (75 = 15/20); el candidato no lo ve.
    results = await client.get(
        f"/api/v1/candidates/{candidate_id}/psychometrics", headers=_auth(env.rh_token)
    )
    assert results.json()[0]["status"] == "completed"
    assert float(results.json()[0]["score"]) == 75.0
    view_after = await client.get(
        "/api/v1/candidate-portal/psychometric", headers=_auth(jwt_token)
    )
    assert view_after.json()["questions"] is None
    assert "score" not in view_after.json()

    # Re-envío → 409.
    resubmit = await client.post(
        "/api/v1/candidate-portal/psychometric/answers",
        json={"answers": {"1": "a", "2": "a"}},
        headers=_auth(jwt_token),
    )
    assert resubmit.status_code == 409


async def test_invalid_and_revoked_magic_links(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    vacancy_id = await _open_vacancy(client, env)
    candidate_id = await _register_candidate(client, env, vacancy_id)
    test_id = await _tenant_test(client, env)

    # Token inventado → 401.
    bogus = await client.post(
        "/api/v1/candidate-portal/exchange", json={"token": "x" * 40}
    )
    assert bogus.status_code == 401

    assigned = await client.post(
        f"/api/v1/candidates/{candidate_id}/psychometrics",
        json={"test_id": test_id},
        headers=_auth(env.rh_token),
    )
    result_id = assigned.json()["result_id"]
    raw_token = assigned.json()["magic_link"].rsplit("/", 1)[1]

    # Cancelar la aplicación revoca el enlace.
    cancelled = await client.post(
        f"/api/v1/candidates/{candidate_id}/psychometrics/{result_id}/cancel",
        headers=_auth(env.rh_token),
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    revoked = await client.post(
        "/api/v1/candidate-portal/exchange", json={"token": raw_token}
    )
    assert revoked.status_code == 401


# --------------------------------------------------------------------- #
# Ejecutor real del bloque psychometric_test del workflow
# --------------------------------------------------------------------- #


async def test_submission_advances_workflow_step(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    template = await client.post(
        "/api/v1/workflow-templates", json={"name": "Con psicométrico"},
        headers=_auth(env.admin_token),
    )
    template_id = template.json()["id"]
    blocks = await client.put(
        f"/api/v1/workflow-templates/{template_id}/blocks",
        json={
            "blocks": [
                {"block_type": "cv_reception", "execution_mode": "manual", "name": "CV"},
                {
                    "block_type": "psychometric_test",
                    "execution_mode": "manual",
                    "name": "Psicométrico",
                    "config": {"passing_score": 50},
                },
                {
                    "block_type": "interview",
                    "execution_mode": "manual",
                    "name": "Entrevista RH",
                    "config": {"interview_type": "hr"},
                },
            ]
        },
        headers=_auth(env.admin_token),
    )
    assert blocks.status_code == 200, blocks.text
    published = await client.post(
        f"/api/v1/workflow-templates/{template_id}/publish", headers=_auth(env.admin_token)
    )
    assert published.status_code == 200

    vacancy_id = await _open_vacancy(client, env, {"workflow_template_id": template_id})
    candidate_id = await _register_candidate(client, env, vacancy_id)

    # Avanzar recepción de CV: queda activo el paso psicométrico.
    advanced = await client.post(
        f"/api/v1/candidates/{candidate_id}/workflow/advance",
        json={},
        headers=_auth(env.rh_token),
    )
    assert advanced.status_code == 200
    assert advanced.json()["current_position"] == 1

    test_id = await _tenant_test(client, env)
    _, jwt_token = await _assign_and_exchange(client, env, candidate_id, test_id)

    # Score 100 ≥ passing_score 50: el paso se completa solo y el flujo
    # encadena a la entrevista.
    submitted = await client.post(
        "/api/v1/candidate-portal/psychometric/answers",
        json={"answers": {"1": "b", "2": "c"}},
        headers=_auth(jwt_token),
    )
    assert submitted.status_code == 200, submitted.text

    workflow = await client.get(
        f"/api/v1/candidates/{candidate_id}/workflow", headers=_auth(env.rh_token)
    )
    steps = workflow.json()["steps"]
    assert steps[1]["status"] == "completed"
    assert steps[2]["status"] == "active"
    candidate = await client.get(
        f"/api/v1/candidates/{candidate_id}", headers=_auth(env.rh_token)
    )
    assert candidate.json()["state"] == "hr_interview"


async def test_low_score_keeps_workflow_step_active(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    template = await client.post(
        "/api/v1/workflow-templates", json={"name": "Umbral alto"},
        headers=_auth(env.admin_token),
    )
    template_id = template.json()["id"]
    await client.put(
        f"/api/v1/workflow-templates/{template_id}/blocks",
        json={
            "blocks": [
                {
                    "block_type": "psychometric_test",
                    "execution_mode": "manual",
                    "name": "Psicométrico",
                    "config": {"passing_score": 90},
                },
                {"block_type": "job_offer", "execution_mode": "manual", "name": "Oferta"},
            ]
        },
        headers=_auth(env.admin_token),
    )
    await client.post(
        f"/api/v1/workflow-templates/{template_id}/publish", headers=_auth(env.admin_token)
    )
    vacancy_id = await _open_vacancy(client, env, {"workflow_template_id": template_id})
    candidate_id = await _register_candidate(client, env, vacancy_id)
    test_id = await _tenant_test(client, env)
    _, jwt_token = await _assign_and_exchange(client, env, candidate_id, test_id)

    # Score 25 < 90: el resultado queda registrado pero el paso sigue
    # activo — la decisión es del RH.
    submitted = await client.post(
        "/api/v1/candidate-portal/psychometric/answers",
        json={"answers": {"1": "a", "2": "b"}},
        headers=_auth(jwt_token),
    )
    assert submitted.status_code == 200

    workflow = await client.get(
        f"/api/v1/candidates/{candidate_id}/workflow", headers=_auth(env.rh_token)
    )
    assert workflow.json()["steps"][0]["status"] == "active"
    candidate = await client.get(
        f"/api/v1/candidates/{candidate_id}", headers=_auth(env.rh_token)
    )
    assert candidate.json()["state"] == "psychometric_done"


async def test_rule_fires_on_psychometric_score(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    vacancy_id = await _open_vacancy(client, env)
    candidate_id = await _register_candidate(client, env, vacancy_id)
    test_id = await _tenant_test(client, env)

    rule = await client.post(
        "/api/v1/rules",
        json={
            "name": "Psicométrico alto pasa a examen técnico",
            "event_type": "state_changed",
            "condition": {
                "all": [
                    {"field": "state", "op": "eq", "value": "psychometric_done"},
                    {"field": "psychometric_score", "op": "gt", "value": 80},
                ]
            },
            "action": {"type": "transition_state", "to_state": "technical_exam"},
        },
        headers=_auth(env.admin_token),
    )
    assert rule.status_code == 201, rule.text

    _, jwt_token = await _assign_and_exchange(client, env, candidate_id, test_id)
    submitted = await client.post(
        "/api/v1/candidate-portal/psychometric/answers",
        json={"answers": {"1": "b", "2": "c"}},  # score 100
        headers=_auth(jwt_token),
    )
    assert submitted.status_code == 200

    candidate = await client.get(
        f"/api/v1/candidates/{candidate_id}", headers=_auth(env.rh_token)
    )
    assert candidate.json()["state"] == "technical_exam"
    history = await client.get(
        f"/api/v1/candidates/{candidate_id}/history", headers=_auth(env.rh_token)
    )
    assert [e["trigger"] for e in history.json()][-2:] == ["candidate", "rule"]


# --------------------------------------------------------------------- #
# Documentos (storage MinIO detrás de un puerto; aquí con fake)
# --------------------------------------------------------------------- #


async def test_document_upload_download_delete(
    client: AsyncClient,
    make_token: TokenFactory,
    fake_identity: FakeIdentityAdmin,
    fake_storage: FakeStorage,
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    vacancy_id = await _open_vacancy(client, env)
    candidate_id = await _register_candidate(client, env, vacancy_id)

    uploaded = await client.post(
        f"/api/v1/candidates/{candidate_id}/documents",
        files={"file": ("cv de carla.pdf", b"%PDF-1.7 contenido", "application/pdf")},
        data={"doc_type": "cv"},
        headers=_auth(env.rh_token),
    )
    assert uploaded.status_code == 201, uploaded.text
    document_id = uploaded.json()["id"]
    assert uploaded.json()["doc_type"] == "cv"
    assert uploaded.json()["file_name"] == "cv_de_carla.pdf"
    assert len(fake_storage.objects) == 1

    # Tipo no permitido → error de dominio.
    rejected = await client.post(
        f"/api/v1/candidates/{candidate_id}/documents",
        files={"file": ("virus.exe", b"MZ", "application/x-msdownload")},
        data={"doc_type": "other"},
        headers=_auth(env.rh_token),
    )
    assert rejected.status_code == 400

    listing = await client.get(
        f"/api/v1/candidates/{candidate_id}/documents", headers=_auth(env.rh_token)
    )
    assert len(listing.json()) == 1

    download = await client.get(
        f"/api/v1/documents/{document_id}/download", headers=_auth(env.rh_token)
    )
    assert download.status_code == 200
    assert download.json()["url"].startswith("http://fake-storage/")

    deleted = await client.delete(
        f"/api/v1/documents/{document_id}", headers=_auth(env.rh_token)
    )
    assert deleted.status_code == 204
    assert len(fake_storage.objects) == 0
    listing_after = await client.get(
        f"/api/v1/candidates/{candidate_id}/documents", headers=_auth(env.rh_token)
    )
    assert listing_after.json() == []
