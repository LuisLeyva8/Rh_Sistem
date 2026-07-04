"""Fase 7: entrevistas, evaluación estructurada y activación del rol
interviewer (solo ve sus entrevistas y captura su evaluación)."""
from httpx import AsyncClient

from tests.conftest import TokenFactory
from tests.integration.conftest import FakeIdentityAdmin
from tests.integration.test_psychometrics_portal_api import (
    _open_vacancy,
    _register_candidate,
)
from tests.integration.test_vacancies_candidates_api import Env, _auth, _setup_env


async def _interviewer(
    client: AsyncClient,
    make_token: TokenFactory,
    fake_identity: FakeIdentityAdmin,
    env: Env,
    email: str = "ivan@acme.mx",
) -> tuple[str, str]:
    """Crea un usuario interviewer y devuelve (id, token)."""
    created = await client.post(
        "/api/v1/users",
        json={
            "email": email,
            "full_name": "Iván Entrevistador",
            "role": "interviewer",
            "temporary_password": "Secret123!",
        },
        headers=_auth(env.admin_token),
    )
    assert created.status_code == 201, created.text
    sub = fake_identity.created[-1]["id"]
    token = make_token(roles=["interviewer"], tenant_id=env.tenant_id, sub=sub)
    return created.json()["id"], token


async def _schedule(
    client: AsyncClient,
    env: Env,
    candidate_id: str,
    interviewer_id: str,
    kind: str = "hr",
) -> str:
    scheduled = await client.post(
        f"/api/v1/candidates/{candidate_id}/interviews",
        json={
            "interviewer_id": interviewer_id,
            "kind": kind,
            "scheduled_at": "2026-07-10T15:00:00Z",
            "duration_minutes": 45,
            "meeting_provider": "google_meet",
            "meeting_url": "https://meet.google.com/abc-defg-hij",
        },
        headers=_auth(env.rh_token),
    )
    assert scheduled.status_code == 201, scheduled.text
    interview_id: str = scheduled.json()["id"]
    return interview_id


async def test_interview_flow_and_interviewer_role(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    vacancy_id = await _open_vacancy(client, env)
    candidate_id = await _register_candidate(client, env, vacancy_id)
    interviewer_id, interviewer_token = await _interviewer(
        client, make_token, fake_identity, env
    )
    _, other_token = await _interviewer(
        client, make_token, fake_identity, env, email="otra@acme.mx"
    )

    interview_id = await _schedule(client, env, candidate_id, interviewer_id)

    # Agendar movió al candidato a hr_interview.
    candidate = await client.get(
        f"/api/v1/candidates/{candidate_id}", headers=_auth(env.rh_token)
    )
    assert candidate.json()["state"] == "hr_interview"

    # El interviewer ve su agenda y el detalle; otro interviewer no.
    mine = await client.get("/api/v1/interviews/mine", headers=_auth(interviewer_token))
    assert mine.status_code == 200, mine.text
    assert [i["id"] for i in mine.json()] == [interview_id]
    detail = await client.get(
        f"/api/v1/interviews/{interview_id}", headers=_auth(interviewer_token)
    )
    assert detail.status_code == 200
    assert detail.json()["meeting_provider"] == "google_meet"
    hidden = await client.get(
        f"/api/v1/interviews/{interview_id}", headers=_auth(other_token)
    )
    assert hidden.status_code == 404

    # El interviewer NO agenda ni lista entrevistas de candidatos.
    forbidden = await client.post(
        f"/api/v1/candidates/{candidate_id}/interviews",
        json={
            "interviewer_id": interviewer_id,
            "kind": "hr",
            "scheduled_at": "2026-07-11T10:00:00Z",
        },
        headers=_auth(interviewer_token),
    )
    assert forbidden.status_code == 403
    forbidden_list = await client.get(
        f"/api/v1/candidates/{candidate_id}/interviews", headers=_auth(interviewer_token)
    )
    assert forbidden_list.status_code == 403

    # Score fuera de 1-5 → 422.
    bad_scores = await client.post(
        f"/api/v1/interviews/{interview_id}/evaluation",
        json={"scores": {"comunicacion": 6}, "recommendation": "yes"},
        headers=_auth(interviewer_token),
    )
    assert bad_scores.status_code == 422

    # Evaluación válida: promedio (5+4)/2=4.5 → 90.00; entrevista completed.
    evaluated = await client.post(
        f"/api/v1/interviews/{interview_id}/evaluation",
        json={
            "scores": {"comunicacion": 5, "cultura": 4},
            "recommendation": "yes",
            "strengths": "Comunica con claridad",
        },
        headers=_auth(interviewer_token),
    )
    assert evaluated.status_code == 201, evaluated.text
    assert float(evaluated.json()["overall_score"]) == 90.0
    detail_after = await client.get(
        f"/api/v1/interviews/{interview_id}", headers=_auth(interviewer_token)
    )
    assert detail_after.json()["status"] == "completed"

    # Mismo evaluador dos veces → 409; otro evaluador (RH) sí puede.
    duplicate = await client.post(
        f"/api/v1/interviews/{interview_id}/evaluation",
        json={"scores": {"comunicacion": 3}, "recommendation": "neutral"},
        headers=_auth(interviewer_token),
    )
    assert duplicate.status_code == 409
    rh_eval = await client.post(
        f"/api/v1/interviews/{interview_id}/evaluation",
        json={"scores": {"tecnica": 4}, "recommendation": "yes"},
        headers=_auth(env.rh_token),
    )
    assert rh_eval.status_code == 201

    evaluations = await client.get(
        f"/api/v1/interviews/{interview_id}/evaluations", headers=_auth(env.rh_token)
    )
    assert len(evaluations.json()) == 2


async def test_interview_lifecycle_and_validation(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    vacancy_id = await _open_vacancy(client, env)
    candidate_id = await _register_candidate(client, env, vacancy_id)
    interviewer_id, interviewer_token = await _interviewer(
        client, make_token, fake_identity, env
    )

    # Entrevistador inexistente → error de dominio.
    bogus = await client.post(
        f"/api/v1/candidates/{candidate_id}/interviews",
        json={
            "interviewer_id": "00000000-0000-0000-0000-00000000dead",
            "kind": "hr",
            "scheduled_at": "2026-07-10T15:00:00Z",
        },
        headers=_auth(env.rh_token),
    )
    assert bogus.status_code == 400

    interview_id = await _schedule(client, env, candidate_id, interviewer_id)

    # Reagendar mientras está scheduled.
    updated = await client.patch(
        f"/api/v1/interviews/{interview_id}",
        json={"scheduled_at": "2026-07-12T09:00:00Z", "duration_minutes": 30},
        headers=_auth(env.rh_token),
    )
    assert updated.status_code == 200
    assert updated.json()["duration_minutes"] == 30

    # Cancelar; después ni evaluar ni reagendar ni re-cancelar.
    cancelled = await client.post(
        f"/api/v1/interviews/{interview_id}/cancel", headers=_auth(env.rh_token)
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    eval_cancelled = await client.post(
        f"/api/v1/interviews/{interview_id}/evaluation",
        json={"scores": {"x": 3}, "recommendation": "neutral"},
        headers=_auth(interviewer_token),
    )
    assert eval_cancelled.status_code == 409
    update_cancelled = await client.patch(
        f"/api/v1/interviews/{interview_id}",
        json={"duration_minutes": 60},
        headers=_auth(env.rh_token),
    )
    assert update_cancelled.status_code == 409

    # No-show en una segunda entrevista.
    second_id = await _schedule(client, env, candidate_id, interviewer_id)
    no_show = await client.post(
        f"/api/v1/interviews/{second_id}/no-show", headers=_auth(env.rh_token)
    )
    assert no_show.status_code == 200
    assert no_show.json()["status"] == "no_show"


async def test_evaluation_completes_matching_workflow_step(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    template = await client.post(
        "/api/v1/workflow-templates", json={"name": "Con entrevistas"},
        headers=_auth(env.admin_token),
    )
    template_id = template.json()["id"]
    blocks = await client.put(
        f"/api/v1/workflow-templates/{template_id}/blocks",
        json={
            "blocks": [
                {
                    "block_type": "interview",
                    "execution_mode": "manual",
                    "name": "Entrevista técnica",
                    "config": {"interview_type": "technical"},
                },
                {"block_type": "job_offer", "execution_mode": "manual", "name": "Oferta"},
            ]
        },
        headers=_auth(env.admin_token),
    )
    assert blocks.status_code == 200, blocks.text
    await client.post(
        f"/api/v1/workflow-templates/{template_id}/publish", headers=_auth(env.admin_token)
    )
    vacancy_id = await _open_vacancy(client, env, {"workflow_template_id": template_id})
    candidate_id = await _register_candidate(client, env, vacancy_id)
    interviewer_id, interviewer_token = await _interviewer(
        client, make_token, fake_identity, env
    )

    # El bloque activo es la entrevista TÉCNICA: evaluar una de RH no lo
    # completa (tipo distinto).
    hr_interview_id = await _schedule(client, env, candidate_id, interviewer_id, kind="hr")
    hr_eval = await client.post(
        f"/api/v1/interviews/{hr_interview_id}/evaluation",
        json={"scores": {"cultura": 5}, "recommendation": "yes"},
        headers=_auth(interviewer_token),
    )
    assert hr_eval.status_code == 201
    workflow = await client.get(
        f"/api/v1/candidates/{candidate_id}/workflow", headers=_auth(env.rh_token)
    )
    assert workflow.json()["steps"][0]["status"] == "active"

    # La técnica sí completa el paso y encadena a la oferta.
    tech_interview_id = await _schedule(
        client, env, candidate_id, interviewer_id, kind="technical"
    )
    tech_eval = await client.post(
        f"/api/v1/interviews/{tech_interview_id}/evaluation",
        json={"scores": {"algoritmos": 4, "sistema": 5}, "recommendation": "strong_yes"},
        headers=_auth(interviewer_token),
    )
    assert tech_eval.status_code == 201, tech_eval.text

    workflow = await client.get(
        f"/api/v1/candidates/{candidate_id}/workflow", headers=_auth(env.rh_token)
    )
    steps = workflow.json()["steps"]
    assert steps[0]["status"] == "completed"
    assert steps[1]["status"] == "active"
    candidate = await client.get(
        f"/api/v1/candidates/{candidate_id}", headers=_auth(env.rh_token)
    )
    assert candidate.json()["state"] == "job_offer"
