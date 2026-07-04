"""Fase 9: embudo, tiempos por etapa, overview, pesos de ranking y snapshot
con explicación IA (worker con LLM fake)."""
from uuid import UUID

from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.analytics.service import run_ranking_explanation
from tests.conftest import TokenFactory
from tests.integration.conftest import FakeIdentityAdmin, FakeJobQueue, FakeLLM
from tests.integration.test_psychometrics_portal_api import (
    TEST_PAYLOAD,
    _open_vacancy,
    _register_candidate,
)
from tests.integration.test_vacancies_candidates_api import _auth, _setup_env


async def test_funnel_stage_times_and_overview(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    vacancy_id = await _open_vacancy(client, env)
    first = await _register_candidate(client, env, vacancy_id)
    await _register_candidate(client, env, vacancy_id, email="beto@mail.com")

    moved = await client.post(
        f"/api/v1/candidates/{first}/transition",
        json={"to_state": "invited", "comment": "Invitación"},
        headers=_auth(env.rh_token),
    )
    assert moved.status_code == 200, moved.text

    funnel = await client.get("/api/v1/analytics/funnel", headers=_auth(env.rh_token))
    assert funnel.status_code == 200, funnel.text
    assert funnel.json()["counts"] == {"new": 1, "invited": 1}
    assert funnel.json()["total"] == 2

    by_vacancy = await client.get(
        f"/api/v1/analytics/funnel?vacancy_id={vacancy_id}", headers=_auth(env.rh_token)
    )
    assert by_vacancy.json()["total"] == 2

    # El candidato movido pasó por 'new': hay una muestra con duración ~0.
    stages = await client.get("/api/v1/analytics/stage-times", headers=_auth(env.rh_token))
    assert stages.status_code == 200, stages.text
    by_state = {row["state"]: row for row in stages.json()}
    assert by_state["new"]["samples"] == 1
    assert by_state["new"]["avg_days"] < 1

    overview = await client.get("/api/v1/analytics/overview", headers=_auth(env.rh_token))
    assert overview.json() == {
        "open_vacancies": 1,
        "total_candidates": 2,
        "active_candidates": 2,
        "hired": 0,
        "rejected": 0,
        "avg_days_to_hire": None,
    }


async def test_ranking_weights_config(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity)

    defaults = await client.get(
        "/api/v1/analytics/ranking-weights", headers=_auth(env.rh_token)
    )
    assert defaults.json() == {
        "ai_match": 40,
        "psychometric": 30,
        "technical_exam": 20,
        "interview": 10,
    }

    denied = await client.put(
        "/api/v1/analytics/ranking-weights",
        json={"ai_match": 50, "psychometric": 30, "technical_exam": 10, "interview": 10},
        headers=_auth(env.rh_token),
    )
    assert denied.status_code == 403

    updated = await client.put(
        "/api/v1/analytics/ranking-weights",
        json={"ai_match": 50, "psychometric": 30, "technical_exam": 10, "interview": 10},
        headers=_auth(env.admin_token),
    )
    assert updated.status_code == 200, updated.text
    again = await client.get(
        "/api/v1/analytics/ranking-weights", headers=_auth(env.rh_token)
    )
    assert again.json()["ai_match"] == 50


async def test_ranking_and_snapshot_with_ai_explanation(
    client: AsyncClient,
    make_token: TokenFactory,
    fake_identity: FakeIdentityAdmin,
    fake_queue: FakeJobQueue,
    db_sessionmaker: async_sessionmaker[AsyncSession],
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    vacancy_id = await _open_vacancy(client, env)
    evaluated = await _register_candidate(client, env, vacancy_id)
    pending = await _register_candidate(client, env, vacancy_id, email="beto@mail.com")

    # Un candidato con psicométrico completado (score 75); el otro sin nada.
    test = await client.post(
        "/api/v1/psychometric-tests", json=TEST_PAYLOAD, headers=_auth(env.admin_token)
    )
    assigned = await client.post(
        f"/api/v1/candidates/{evaluated}/psychometrics",
        json={"test_id": test.json()["id"]},
        headers=_auth(env.rh_token),
    )
    raw_token = assigned.json()["magic_link"].rsplit("/", 1)[1]
    exchanged = await client.post("/api/v1/candidate-portal/exchange", json={"token": raw_token})
    submitted = await client.post(
        "/api/v1/candidate-portal/psychometric/answers",
        json={"answers": {"1": "b", "2": "b"}},  # 15/20 → 75
        headers=_auth(exchanged.json()["access_token"]),
    )
    assert submitted.status_code == 200, submitted.text

    ranking = await client.get(
        f"/api/v1/vacancies/{vacancy_id}/ranking", headers=_auth(env.rh_token)
    )
    assert ranking.status_code == 200, ranking.text
    entries = ranking.json()["entries"]
    assert entries[0]["candidate_id"] == evaluated
    assert entries[0]["total_score"] == 75.0
    assert entries[0]["components"]["psychometric"] == 75.0
    assert entries[1]["candidate_id"] == pending
    assert entries[1]["total_score"] is None

    # Snapshot: persiste y encola la explicación IA.
    snapshot = await client.post(
        f"/api/v1/vacancies/{vacancy_id}/ranking/snapshot", headers=_auth(env.rh_token)
    )
    assert snapshot.status_code == 202, snapshot.text
    snapshot_id = snapshot.json()["snapshot_id"]
    assert (
        "explain_ranking",
        {"tenant_id": env.tenant_id, "snapshot_id": snapshot_id},
    ) in fake_queue.jobs

    fake_llm = FakeLLM(
        [
            {
                "explanations": [
                    {"position": 1, "explanation": "Lidera por su psicométrico de 75."},
                    {"position": 2, "explanation": "Sin evaluaciones aún; falta todo."},
                ]
            }
        ]
    )
    async with db_sessionmaker() as session, session.begin():
        await session.execute(
            text("SELECT set_config('app.current_tenant', :tenant_id, true)"),
            {"tenant_id": env.tenant_id},
        )
        ok = await run_ranking_explanation(
            session,
            fake_llm,
            tenant_id=UUID(env.tenant_id),
            snapshot_id=UUID(snapshot_id),
        )
    assert ok is True

    latest = await client.get(
        f"/api/v1/vacancies/{vacancy_id}/ranking/snapshot", headers=_auth(env.rh_token)
    )
    assert latest.status_code == 200, latest.text
    assert latest.json()["snapshot_id"] == snapshot_id
    assert latest.json()["entries"][0]["ai_explanation"].startswith("Lidera")

    usage = await client.get("/api/v1/ai/usage", headers=_auth(env.admin_token))
    by_op = {row["operation"]: row for row in usage.json()}
    assert by_op["ranking_explanation"]["calls"] == 1
