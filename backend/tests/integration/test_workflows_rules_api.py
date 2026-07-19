from typing import Any

from httpx import AsyncClient

from tests.conftest import TokenFactory
from tests.integration.conftest import FakeIdentityAdmin, FakeJobQueue
from tests.integration.test_vacancies_candidates_api import (
    VACANCY_PAYLOAD,
    Env,
    _auth,
    _setup_env,
)

FULL_FUNNEL_BLOCKS: list[dict[str, Any]] = [
    {"block_type": "cv_reception", "execution_mode": "manual", "name": "Recepción de CV"},
    {
        "block_type": "send_message",
        "execution_mode": "automatic",
        "name": "Invitación",
        "config": {"template_code": "invitacion", "channel": "email"},
    },
    {"block_type": "psychometric_test", "execution_mode": "manual", "name": "Psicométrico"},
    {
        "block_type": "interview",
        "execution_mode": "manual",
        "name": "Entrevista RH",
        "config": {"interview_type": "hr"},
    },
    {"block_type": "job_offer", "execution_mode": "manual", "name": "Oferta"},
    {"block_type": "hiring", "execution_mode": "manual", "name": "Contratación"},
]


async def _published_template(
    client: AsyncClient, env: Env, blocks: list[dict[str, Any]] | None = None
) -> str:
    created = await client.post(
        "/api/v1/workflow-templates",
        json={"name": "Flujo estándar", "description": "Embudo completo"},
        headers=_auth(env.admin_token),
    )
    assert created.status_code == 201, created.text
    template_id: str = created.json()["id"]
    replaced = await client.put(
        f"/api/v1/workflow-templates/{template_id}/blocks",
        json={"blocks": blocks or FULL_FUNNEL_BLOCKS},
        headers=_auth(env.admin_token),
    )
    assert replaced.status_code == 200, replaced.text
    published = await client.post(
        f"/api/v1/workflow-templates/{template_id}/publish", headers=_auth(env.admin_token)
    )
    assert published.status_code == 200, published.text
    return template_id


async def _open_vacancy_with_workflow(
    client: AsyncClient, env: Env, template_id: str
) -> str:
    payload = {**VACANCY_PAYLOAD, "workflow_template_id": template_id}
    created = await client.post(
        "/api/v1/vacancies", json=payload, headers=_auth(env.admin_token)
    )
    assert created.status_code == 201, created.text
    vacancy_id: str = created.json()["id"]
    opened = await client.patch(
        f"/api/v1/vacancies/{vacancy_id}", json={"status": "open"}, headers=_auth(env.admin_token)
    )
    assert opened.status_code == 200, opened.text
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


# --------------------------------------------------------------------- #
# Plantillas
# --------------------------------------------------------------------- #


async def test_template_lifecycle_and_permissions(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity)

    # RH no administra plantillas.
    denied = await client.post(
        "/api/v1/workflow-templates", json={"name": "Flujo"}, headers=_auth(env.rh_token)
    )
    assert denied.status_code == 403

    created = await client.post(
        "/api/v1/workflow-templates", json={"name": "Flujo"}, headers=_auth(env.admin_token)
    )
    assert created.status_code == 201
    template_id = created.json()["id"]
    assert created.json()["status"] == "draft"
    assert created.json()["version"] == 1

    # Publicar sin bloques → error de dominio.
    empty_publish = await client.post(
        f"/api/v1/workflow-templates/{template_id}/publish", headers=_auth(env.admin_token)
    )
    assert empty_publish.status_code == 400

    # Config inválida (typo en la clave) → error de dominio con detalle.
    bad_blocks = await client.put(
        f"/api/v1/workflow-templates/{template_id}/blocks",
        json={
            "blocks": [
                {
                    "block_type": "send_message",
                    "execution_mode": "automatic",
                    "name": "Invitación",
                    "config": {"template_kode": "x"},
                }
            ]
        },
        headers=_auth(env.admin_token),
    )
    assert bad_blocks.status_code == 400
    assert bad_blocks.json()["error"]["details"]["block_type"] == "send_message"

    replaced = await client.put(
        f"/api/v1/workflow-templates/{template_id}/blocks",
        json={"blocks": FULL_FUNNEL_BLOCKS},
        headers=_auth(env.admin_token),
    )
    assert replaced.status_code == 200
    positions = [b["position"] for b in replaced.json()]
    assert positions == list(range(len(FULL_FUNNEL_BLOCKS)))

    published = await client.post(
        f"/api/v1/workflow-templates/{template_id}/publish", headers=_auth(env.admin_token)
    )
    assert published.status_code == 200
    assert published.json()["status"] == "published"

    # Publicada = inmutable.
    patch_after = await client.patch(
        f"/api/v1/workflow-templates/{template_id}",
        json={"name": "Otro nombre"},
        headers=_auth(env.admin_token),
    )
    assert patch_after.status_code == 409
    blocks_after = await client.put(
        f"/api/v1/workflow-templates/{template_id}/blocks",
        json={"blocks": FULL_FUNNEL_BLOCKS},
        headers=_auth(env.admin_token),
    )
    assert blocks_after.status_code == 409

    # Nueva versión editable, con bloques clonados.
    clone = await client.post(
        f"/api/v1/workflow-templates/{template_id}/new-version",
        headers=_auth(env.admin_token),
    )
    assert clone.status_code == 201
    assert clone.json()["version"] == 2
    assert clone.json()["status"] == "draft"
    assert len(clone.json()["blocks"]) == len(FULL_FUNNEL_BLOCKS)


async def test_template_tenant_isolation(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env_a = await _setup_env(client, make_token, fake_identity, "EmpresaA")
    env_b = await _setup_env(client, make_token, fake_identity, "EmpresaB")
    template_id = await _published_template(client, env_a)

    cross_get = await client.get(
        f"/api/v1/workflow-templates/{template_id}", headers=_auth(env_b.admin_token)
    )
    assert cross_get.status_code == 404


async def test_vacancy_requires_published_template(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    draft = await client.post(
        "/api/v1/workflow-templates", json={"name": "Borrador"}, headers=_auth(env.admin_token)
    )
    draft_id = draft.json()["id"]

    payload = {**VACANCY_PAYLOAD, "workflow_template_id": draft_id}
    rejected = await client.post(
        "/api/v1/vacancies", json=payload, headers=_auth(env.admin_token)
    )

    assert rejected.status_code == 400
    assert rejected.json()["error"]["code"] == "domain_error"


# --------------------------------------------------------------------- #
# Instancias: candidato avanza por el flujo
# --------------------------------------------------------------------- #


async def test_candidate_workflow_end_to_end(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    template_id = await _published_template(client, env)
    vacancy_id = await _open_vacancy_with_workflow(client, env, template_id)
    candidate_id = await _register_candidate(client, env, vacancy_id)

    # Instancia creada con snapshot; primer paso manual activo.
    instance = await client.get(
        f"/api/v1/candidates/{candidate_id}/workflow", headers=_auth(env.rh_token)
    )
    assert instance.status_code == 200, instance.text
    body = instance.json()
    assert body["status"] == "active"
    assert body["current_position"] == 0
    assert body["template_version"] == 1
    assert [s["status"] for s in body["steps"]] == ["active"] + ["pending"] * 5

    # advance 1: completa recepción CV; invitación automática encadena y
    # deja activo el psicométrico.
    advanced = await client.post(
        f"/api/v1/candidates/{candidate_id}/workflow/advance",
        json={"comment": "CV recibido"},
        headers=_auth(env.rh_token),
    )
    assert advanced.status_code == 200, advanced.text
    body = advanced.json()
    assert [s["status"] for s in body["steps"]][:3] == ["completed", "completed", "active"]
    candidate = await client.get(
        f"/api/v1/candidates/{candidate_id}", headers=_auth(env.rh_token)
    )
    assert candidate.json()["state"] == "psychometric_pending"

    # advance 2-4: psicométrico → entrevista RH → oferta.
    for expected_state in ("hr_interview", "job_offer", "job_offer"):
        advanced = await client.post(
            f"/api/v1/candidates/{candidate_id}/workflow/advance",
            json={},
            headers=_auth(env.rh_token),
        )
        assert advanced.status_code == 200, advanced.text
        candidate = await client.get(
            f"/api/v1/candidates/{candidate_id}", headers=_auth(env.rh_token)
        )
        assert candidate.json()["state"] == expected_state

    # advance final: contratación → hired e instancia completada.
    final = await client.post(
        f"/api/v1/candidates/{candidate_id}/workflow/advance",
        json={"comment": "Bienvenida firmada"},
        headers=_auth(env.rh_token),
    )
    assert final.status_code == 200, final.text
    assert final.json()["status"] == "completed"
    assert final.json()["current_position"] is None
    assert all(s["status"] in ("completed", "skipped") for s in final.json()["steps"])

    candidate = await client.get(
        f"/api/v1/candidates/{candidate_id}", headers=_auth(env.rh_token)
    )
    assert candidate.json()["state"] == "hired"

    # El historial registra las transiciones con trigger workflow.
    history = await client.get(
        f"/api/v1/candidates/{candidate_id}/history", headers=_auth(env.rh_token)
    )
    triggers = {e["trigger"] for e in history.json()}
    assert "workflow" in triggers
    assert history.json()[-1]["to_state"] == "hired"

    # Instancia terminada: no se puede avanzar más.
    extra = await client.post(
        f"/api/v1/candidates/{candidate_id}/workflow/advance",
        json={},
        headers=_auth(env.rh_token),
    )
    assert extra.status_code == 400


async def test_workflow_skip_step(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    template_id = await _published_template(client, env)
    vacancy_id = await _open_vacancy_with_workflow(client, env, template_id)
    candidate_id = await _register_candidate(client, env, vacancy_id)

    skipped = await client.post(
        f"/api/v1/candidates/{candidate_id}/workflow/skip",
        json={"comment": "Sin CV, llegó por referencia"},
        headers=_auth(env.rh_token),
    )

    assert skipped.status_code == 200, skipped.text
    steps = skipped.json()["steps"]
    assert steps[0]["status"] == "skipped"
    assert steps[1]["status"] == "completed"  # invitación automática
    assert steps[2]["status"] == "active"
    candidate = await client.get(
        f"/api/v1/candidates/{candidate_id}", headers=_auth(env.rh_token)
    )
    assert candidate.json()["state"] == "psychometric_pending"


async def test_candidate_without_workflow_returns_404(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    vacancy = await client.post(
        "/api/v1/vacancies", json=VACANCY_PAYLOAD, headers=_auth(env.admin_token)
    )
    vacancy_id = vacancy.json()["id"]
    await client.patch(
        f"/api/v1/vacancies/{vacancy_id}", json={"status": "open"}, headers=_auth(env.admin_token)
    )
    candidate_id = await _register_candidate(client, env, vacancy_id)

    response = await client.get(
        f"/api/v1/candidates/{candidate_id}/workflow", headers=_auth(env.rh_token)
    )

    assert response.status_code == 404


# --------------------------------------------------------------------- #
# Reglas
# --------------------------------------------------------------------- #


async def test_rule_state_changed_transitions_candidate_once(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    vacancy = await client.post(
        "/api/v1/vacancies", json=VACANCY_PAYLOAD, headers=_auth(env.admin_token)
    )
    vacancy_id = vacancy.json()["id"]
    await client.patch(
        f"/api/v1/vacancies/{vacancy_id}", json={"status": "open"}, headers=_auth(env.admin_token)
    )

    # Configurar reglas es de tenant_admin.
    denied = await client.post(
        "/api/v1/rules",
        json={
            "name": "No debería crearse",
            "event_type": "state_changed",
            "condition": {"field": "state", "op": "eq", "value": "new"},
            "action": {"type": "advance_workflow"},
        },
        headers=_auth(env.rh_token),
    )
    assert denied.status_code == 403

    rule = await client.post(
        "/api/v1/rules",
        json={
            "name": "Entrevista aprobada pasa a oferta",
            "event_type": "state_changed",
            "condition": {"field": "state", "op": "eq", "value": "hr_interview"},
            "action": {"type": "transition_state", "to_state": "job_offer"},
        },
        headers=_auth(env.admin_token),
    )
    assert rule.status_code == 201, rule.text
    rule_id = rule.json()["id"]

    candidate_id = await _register_candidate(client, env, vacancy_id)
    moved = await client.post(
        f"/api/v1/candidates/{candidate_id}/transition",
        json={"to_state": "hr_interview"},
        headers=_auth(env.rh_token),
    )
    assert moved.status_code == 200, moved.text
    # La regla se ejecutó dentro del mismo request: el candidato ya avanzó.
    assert moved.json()["state"] == "job_offer"

    history = await client.get(
        f"/api/v1/candidates/{candidate_id}/history", headers=_auth(env.rh_token)
    )
    rule_entries = [e for e in history.json() if e["trigger"] == "rule"]
    assert len(rule_entries) == 1
    assert rule_entries[0]["to_state"] == "job_offer"
    assert rule_entries[0]["changed_by"] is None

    executions = await client.get(
        f"/api/v1/rules/{rule_id}/executions", headers=_auth(env.admin_token)
    )
    assert executions.status_code == 200
    assert len(executions.json()) == 1
    assert executions.json()[0]["outcome"] == "success"


async def test_rule_advance_workflow_action(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    template_id = await _published_template(client, env)
    vacancy_id = await _open_vacancy_with_workflow(client, env, template_id)

    rule = await client.post(
        "/api/v1/rules",
        json={
            "name": "Invitado avanza workflow",
            "event_type": "state_changed",
            "condition": {"field": "state", "op": "eq", "value": "invited"},
            "action": {"type": "advance_workflow"},
        },
        headers=_auth(env.admin_token),
    )
    assert rule.status_code == 201, rule.text

    candidate_id = await _register_candidate(client, env, vacancy_id)
    # Transición manual a invited: la regla completa el paso de recepción de
    # CV y el flujo encadena hasta dejar activo el psicométrico.
    moved = await client.post(
        f"/api/v1/candidates/{candidate_id}/transition",
        json={"to_state": "invited"},
        headers=_auth(env.rh_token),
    )
    assert moved.status_code == 200, moved.text
    assert moved.json()["state"] == "psychometric_pending"

    workflow = await client.get(
        f"/api/v1/candidates/{candidate_id}/workflow", headers=_auth(env.rh_token)
    )
    steps = workflow.json()["steps"]
    assert steps[0]["status"] == "completed"
    assert steps[2]["status"] == "active"


async def test_rule_crud_and_send_message_stub(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    vacancy = await client.post(
        "/api/v1/vacancies", json=VACANCY_PAYLOAD, headers=_auth(env.admin_token)
    )
    vacancy_id = vacancy.json()["id"]
    await client.patch(
        f"/api/v1/vacancies/{vacancy_id}", json={"status": "open"}, headers=_auth(env.admin_token)
    )

    rule = await client.post(
        "/api/v1/rules",
        json={
            "name": "Recordatorio a invitados",
            "event_type": "state_changed",
            "condition": {"field": "state", "op": "eq", "value": "invited"},
            "action": {
                "type": "send_message",
                "template_code": "recordatorio",
                "channel": "whatsapp",
            },
        },
        headers=_auth(env.admin_token),
    )
    assert rule.status_code == 201, rule.text
    rule_id = rule.json()["id"]

    # Condición inválida (campo fuera de la whitelist) → 422 de Pydantic.
    invalid = await client.post(
        "/api/v1/rules",
        json={
            "name": "Regla rota",
            "event_type": "state_changed",
            "condition": {"field": "salary", "op": "eq", "value": 1},
            "action": {"type": "advance_workflow"},
        },
        headers=_auth(env.admin_token),
    )
    assert invalid.status_code == 422

    candidate_id = await _register_candidate(client, env, vacancy_id)
    await client.post(
        f"/api/v1/candidates/{candidate_id}/transition",
        json={"to_state": "invited"},
        headers=_auth(env.rh_token),
    )

    # La mensajería llega en la Fase 8: la ejecución queda como skipped.
    executions = await client.get(
        f"/api/v1/rules/{rule_id}/executions", headers=_auth(env.admin_token)
    )
    assert len(executions.json()) == 1
    assert executions.json()[0]["outcome"] == "skipped"

    # Desactivar y borrar.
    toggled = await client.patch(
        f"/api/v1/rules/{rule_id}", json={"is_active": False}, headers=_auth(env.admin_token)
    )
    assert toggled.status_code == 200
    assert toggled.json()["is_active"] is False
    deleted = await client.delete(f"/api/v1/rules/{rule_id}", headers=_auth(env.admin_token))
    assert deleted.status_code == 204
    listing = await client.get("/api/v1/rules", headers=_auth(env.admin_token))
    assert listing.json()["total"] == 0


async def test_rule_analyze_cv_action(
    client: AsyncClient,
    make_token: TokenFactory,
    fake_identity: FakeIdentityAdmin,
    fake_queue: FakeJobQueue,
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    vacancy = await client.post(
        "/api/v1/vacancies", json=VACANCY_PAYLOAD, headers=_auth(env.admin_token)
    )
    vacancy_id = vacancy.json()["id"]
    await client.patch(
        f"/api/v1/vacancies/{vacancy_id}", json={"status": "open"}, headers=_auth(env.admin_token)
    )

    rule = await client.post(
        "/api/v1/rules",
        json={
            "name": "Invitado dispara análisis de CV",
            "event_type": "state_changed",
            "condition": {"field": "state", "op": "eq", "value": "invited"},
            "action": {"type": "analyze_cv"},
        },
        headers=_auth(env.admin_token),
    )
    assert rule.status_code == 201, rule.text
    rule_id = rule.json()["id"]

    candidate_id = await _register_candidate(client, env, vacancy_id)
    moved = await client.post(
        f"/api/v1/candidates/{candidate_id}/transition",
        json={"to_state": "invited"},
        headers=_auth(env.rh_token),
    )
    assert moved.status_code == 200, moved.text

    assert (
        "analyze_candidate_cv",
        {"tenant_id": env.tenant_id, "candidate_id": candidate_id},
    ) in fake_queue.jobs

    executions = await client.get(
        f"/api/v1/rules/{rule_id}/executions", headers=_auth(env.admin_token)
    )
    assert executions.status_code == 200
    assert len(executions.json()) == 1
    assert executions.json()[0]["outcome"] == "success"
