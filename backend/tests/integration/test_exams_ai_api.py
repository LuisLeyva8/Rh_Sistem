"""Fase 6: exámenes técnicos generados por IA, análisis de CV y consumo IA.

Los endpoints encolan jobs (cola fake); las corridas del worker se ejecutan
directamente contra la BD de prueba con un LLM fake, igual que lo haría arq.
"""
from typing import Any
from uuid import UUID

from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.ai.service import run_cv_analysis
from app.modules.exams.generation import run_exam_generation
from app.modules.exams.grading import run_exam_grading
from tests.conftest import TokenFactory
from tests.integration.conftest import (
    FakeIdentityAdmin,
    FakeJobQueue,
    FakeLLM,
    FakeStorage,
)
from tests.integration.test_psychometrics_portal_api import (
    _open_vacancy,
    _register_candidate,
)
from tests.integration.test_vacancies_candidates_api import Env, _auth, _setup_env

GENERATED_MC_ONLY: dict[str, Any] = {
    "title": "Examen Backend Senior",
    "description": "Evalúa Python, FastAPI y PostgreSQL",
    "questions": [
        {
            "id": 1,
            "kind": "multiple_choice",
            "text": "¿Qué hace un índice?",
            "points": 1,
            "options": [
                {"value": "a", "label": "Acelera búsquedas"},
                {"value": "b", "label": "Comprime datos"},
            ],
            "correct_value": "a",
            "expected_answer": None,
        },
        {
            "id": 2,
            "kind": "multiple_choice",
            "text": "¿Qué es asyncio?",
            "points": 1,
            "options": [
                {"value": "a", "label": "Concurrencia cooperativa"},
                {"value": "b", "label": "Multiproceso"},
            ],
            "correct_value": "a",
            "expected_answer": None,
        },
    ],
}

GENERATED_WITH_OPEN: dict[str, Any] = {
    "title": "Examen con abiertas",
    "description": "MC + abierta",
    "questions": [
        GENERATED_MC_ONLY["questions"][0],
        {
            "id": 2,
            "kind": "open",
            "text": "Explica RLS en PostgreSQL",
            "points": 2,
            "options": None,
            "correct_value": None,
            "expected_answer": "Políticas por fila que filtran según el rol/contexto",
        },
    ],
}

CV_ANALYSIS_RESPONSE: dict[str, Any] = {
    "summary": {
        "profile_summary": "Backend senior con 8 años en Python",
        "experience_years": 8,
        "roles": ["Backend Developer"],
        "education": ["Ing. Sistemas"],
        "technologies": ["python", "fastapi", "postgresql"],
        "achievements": ["Migró un monolito a servicios"],
    },
    "match_score": 85.5,
    "match_explanation": "Cubre stack y seniority; sin brechas relevantes.",
    "criteria_breakdown": [
        {"criterion": "Experiencia", "match_level": "cumple", "detail": "8 años vs. 5+ requeridos."},
        {"criterion": "Seniority", "match_level": "cumple", "detail": "Perfil senior acorde a la vacante."},
        {"criterion": "Tecnologías", "match_level": "cumple", "detail": "Python/FastAPI/PostgreSQL cubiertos."},
        {"criterion": "Formación", "match_level": "cumple", "detail": "Ing. Sistemas, acorde al puesto."},
        {"criterion": "Competencias", "match_level": "parcial", "detail": "No hay evidencia de liderazgo de equipo."},
    ],
}


async def _run_in_tenant(
    db_sessionmaker: async_sessionmaker[AsyncSession], tenant_id: str, coro_factory: Any
) -> Any:
    """Ejecuta una corrida de worker con el GUC RLS del tenant, como arq."""
    async with db_sessionmaker() as session, session.begin():
        await session.execute(
            text("SELECT set_config('app.current_tenant', :tenant_id, true)"),
            {"tenant_id": tenant_id},
        )
        return await coro_factory(session)


async def _generated_exam(
    client: AsyncClient,
    env: Env,
    vacancy_id: str,
    db_sessionmaker: async_sessionmaker[AsyncSession],
    response: dict[str, Any],
) -> str:
    created = await client.post(
        f"/api/v1/vacancies/{vacancy_id}/technical-exams",
        json={"question_count": 5},
        headers=_auth(env.rh_token),
    )
    assert created.status_code == 202, created.text
    exam_id: str = created.json()["id"]
    assert created.json()["status"] == "generating"

    fake_llm = FakeLLM([response])
    ok = await _run_in_tenant(
        db_sessionmaker,
        env.tenant_id,
        lambda s: run_exam_generation(
            s, fake_llm, tenant_id=UUID(env.tenant_id), exam_id=UUID(exam_id)
        ),
    )
    assert ok is True
    return exam_id


async def _assign_and_exchange_exam(
    client: AsyncClient, env: Env, candidate_id: str, exam_id: str
) -> tuple[str, str]:
    assigned = await client.post(
        f"/api/v1/candidates/{candidate_id}/technical-exams",
        json={"exam_id": exam_id},
        headers=_auth(env.rh_token),
    )
    assert assigned.status_code == 201, assigned.text
    raw_token = assigned.json()["magic_link"].rsplit("/", 1)[1]
    exchanged = await client.post("/api/v1/candidate-portal/exchange", json={"token": raw_token})
    assert exchanged.status_code == 200, exchanged.text
    assert exchanged.json()["purpose"] == "technical_exam"
    return assigned.json()["result_id"], exchanged.json()["access_token"]


# --------------------------------------------------------------------- #
# Generación y aplicación (solo opción múltiple: se califica en línea)
# --------------------------------------------------------------------- #


async def test_exam_generation_and_mc_only_flow(
    client: AsyncClient,
    make_token: TokenFactory,
    fake_identity: FakeIdentityAdmin,
    fake_queue: FakeJobQueue,
    db_sessionmaker: async_sessionmaker[AsyncSession],
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    vacancy_id = await _open_vacancy(client, env)
    candidate_id = await _register_candidate(client, env, vacancy_id)

    exam_id = await _generated_exam(
        client, env, vacancy_id, db_sessionmaker, GENERATED_MC_ONLY
    )
    assert ("generate_technical_exam", {"tenant_id": env.tenant_id, "exam_id": exam_id}) in (
        fake_queue.jobs
    )

    # RH ve el examen completo (con respuestas correctas).
    detail = await client.get(
        f"/api/v1/technical-exams/{exam_id}", headers=_auth(env.rh_token)
    )
    assert detail.status_code == 200, detail.text
    assert detail.json()["status"] == "ready"
    assert detail.json()["title"] == "Examen Backend Senior"
    assert detail.json()["questions"][0]["correct_value"] == "a"

    listing = await client.get(
        f"/api/v1/vacancies/{vacancy_id}/technical-exams", headers=_auth(env.rh_token)
    )
    assert len(listing.json()) == 1

    result_id, jwt_token = await _assign_and_exchange_exam(client, env, candidate_id, exam_id)

    # La asignación movió al candidato a technical_exam; duplicado → 409.
    candidate = await client.get(
        f"/api/v1/candidates/{candidate_id}", headers=_auth(env.rh_token)
    )
    assert candidate.json()["state"] == "technical_exam"
    duplicate = await client.post(
        f"/api/v1/candidates/{candidate_id}/technical-exams",
        json={"exam_id": exam_id},
        headers=_auth(env.rh_token),
    )
    assert duplicate.status_code == 409

    # El candidato ve preguntas sin respuestas correctas ni guías.
    view = await client.get(
        "/api/v1/candidate-portal/technical-exam", headers=_auth(jwt_token)
    )
    assert view.status_code == 200, view.text
    assert view.json()["status"] == "pending"
    assert all(
        "correct_value" not in q and "expected_answer" not in q
        for q in view.json()["questions"]
    )

    # Respuestas incompletas → error de dominio.
    incomplete = await client.post(
        "/api/v1/candidate-portal/technical-exam/answers",
        json={"answers": {"1": "a"}},
        headers=_auth(jwt_token),
    )
    assert incomplete.status_code == 400

    # Solo MC: se califica en línea, sin LLM. 1 de 2 correctas = 50.
    submitted = await client.post(
        "/api/v1/candidate-portal/technical-exam/answers",
        json={"answers": {"1": "a", "2": "b"}},
        headers=_auth(jwt_token),
    )
    assert submitted.status_code == 200, submitted.text
    assert submitted.json()["status"] == "graded"
    assert "score" not in submitted.json()

    results = await client.get(
        f"/api/v1/candidates/{candidate_id}/technical-exams", headers=_auth(env.rh_token)
    )
    assert results.json()[0]["id"] == result_id
    assert results.json()[0]["status"] == "graded"
    assert float(results.json()[0]["score"]) == 50.0

    # Re-envío → 409; el candidato ya no ve preguntas ni score.
    resubmit = await client.post(
        "/api/v1/candidate-portal/technical-exam/answers",
        json={"answers": {"1": "a", "2": "a"}},
        headers=_auth(jwt_token),
    )
    assert resubmit.status_code == 409
    view_after = await client.get(
        "/api/v1/candidate-portal/technical-exam", headers=_auth(jwt_token)
    )
    assert view_after.json()["questions"] is None
    assert "score" not in view_after.json()


async def test_failed_generation_and_not_ready_assignment(
    client: AsyncClient,
    make_token: TokenFactory,
    fake_identity: FakeIdentityAdmin,
    db_sessionmaker: async_sessionmaker[AsyncSession],
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    vacancy_id = await _open_vacancy(client, env)
    candidate_id = await _register_candidate(client, env, vacancy_id)

    created = await client.post(
        f"/api/v1/vacancies/{vacancy_id}/technical-exams",
        json={},
        headers=_auth(env.rh_token),
    )
    exam_id = created.json()["id"]

    # Asignar un examen aún en generación → 409.
    not_ready = await client.post(
        f"/api/v1/candidates/{candidate_id}/technical-exams",
        json={"exam_id": exam_id},
        headers=_auth(env.rh_token),
    )
    assert not_ready.status_code == 400

    # Salida inválida del modelo → examen failed con detalle, sin excepción.
    fake_llm = FakeLLM(
        [{"title": "x", "description": "y", "questions": [{"id": 1, "kind": "open"}]}]
    )
    ok = await _run_in_tenant(
        db_sessionmaker,
        env.tenant_id,
        lambda s: run_exam_generation(
            s, fake_llm, tenant_id=UUID(env.tenant_id), exam_id=UUID(exam_id)
        ),
    )
    assert ok is False
    detail = await client.get(
        f"/api/v1/technical-exams/{exam_id}", headers=_auth(env.rh_token)
    )
    assert detail.json()["status"] == "failed"
    assert detail.json()["generation_error"]


# --------------------------------------------------------------------- #
# Abiertas: calificación IA en worker + ejecutor del bloque technical_exam
# --------------------------------------------------------------------- #


async def test_open_questions_grading_advances_workflow(
    client: AsyncClient,
    make_token: TokenFactory,
    fake_identity: FakeIdentityAdmin,
    fake_queue: FakeJobQueue,
    db_sessionmaker: async_sessionmaker[AsyncSession],
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    template = await client.post(
        "/api/v1/workflow-templates", json={"name": "Con examen"},
        headers=_auth(env.admin_token),
    )
    template_id = template.json()["id"]
    blocks = await client.put(
        f"/api/v1/workflow-templates/{template_id}/blocks",
        json={
            "blocks": [
                {
                    "block_type": "technical_exam",
                    "execution_mode": "manual",
                    "name": "Examen técnico",
                    "config": {"passing_score": 60},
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

    exam_id = await _generated_exam(
        client, env, vacancy_id, db_sessionmaker, GENERATED_WITH_OPEN
    )
    result_id, jwt_token = await _assign_and_exchange_exam(client, env, candidate_id, exam_id)

    # Con abiertas: queda submitted y se encola la calificación IA.
    submitted = await client.post(
        "/api/v1/candidate-portal/technical-exam/answers",
        json={"answers": {"1": "a", "2": "RLS filtra filas por política"}},
        headers=_auth(jwt_token),
    )
    assert submitted.status_code == 200, submitted.text
    assert submitted.json()["status"] == "submitted"
    assert ("grade_exam_result", {"tenant_id": env.tenant_id, "result_id": result_id}) in (
        fake_queue.jobs
    )

    # Corrida del worker: MC 1/1 + abierta 2/2 = 100 ≥ 60 → el paso del
    # workflow se completa y encadena a la oferta.
    fake_llm = FakeLLM([{"grades": [{"question_id": 2, "score": 2, "feedback": "Completa"}]}])
    ok = await _run_in_tenant(
        db_sessionmaker,
        env.tenant_id,
        lambda s: run_exam_grading(
            s, fake_llm, tenant_id=UUID(env.tenant_id), result_id=UUID(result_id)
        ),
    )
    assert ok is True

    results = await client.get(
        f"/api/v1/candidates/{candidate_id}/technical-exams", headers=_auth(env.rh_token)
    )
    graded = results.json()[0]
    assert graded["status"] == "graded"
    assert float(graded["score"]) == 100.0
    open_detail = [d for d in graded["grading_detail"] if d["kind"] == "open"][0]
    assert open_detail["feedback"] == "Completa"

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


async def test_rule_fires_on_technical_exam_score(
    client: AsyncClient,
    make_token: TokenFactory,
    fake_identity: FakeIdentityAdmin,
    db_sessionmaker: async_sessionmaker[AsyncSession],
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    vacancy_id = await _open_vacancy(client, env)
    candidate_id = await _register_candidate(client, env, vacancy_id)

    rule = await client.post(
        "/api/v1/rules",
        json={
            "name": "Examen alto pasa a oferta",
            "event_type": "state_changed",
            "condition": {
                "all": [
                    {"field": "state", "op": "eq", "value": "technical_exam"},
                    {"field": "technical_exam_score", "op": "gt", "value": 80},
                ]
            },
            "action": {"type": "transition_state", "to_state": "job_offer"},
        },
        headers=_auth(env.admin_token),
    )
    assert rule.status_code == 201, rule.text

    exam_id = await _generated_exam(
        client, env, vacancy_id, db_sessionmaker, GENERATED_MC_ONLY
    )
    _, jwt_token = await _assign_and_exchange_exam(client, env, candidate_id, exam_id)

    # Solo MC (2/2 = 100): se califica en línea y la regla dispara ahí mismo.
    submitted = await client.post(
        "/api/v1/candidate-portal/technical-exam/answers",
        json={"answers": {"1": "a", "2": "a"}},
        headers=_auth(jwt_token),
    )
    assert submitted.status_code == 200, submitted.text

    candidate = await client.get(
        f"/api/v1/candidates/{candidate_id}", headers=_auth(env.rh_token)
    )
    assert candidate.json()["state"] == "job_offer"
    history = await client.get(
        f"/api/v1/candidates/{candidate_id}/history", headers=_auth(env.rh_token)
    )
    assert history.json()[-1]["trigger"] == "rule"


# --------------------------------------------------------------------- #
# Análisis de CV con IA + consumo por tenant
# --------------------------------------------------------------------- #


async def test_cv_upload_queues_analysis_and_fills_ai_fields(
    client: AsyncClient,
    make_token: TokenFactory,
    fake_identity: FakeIdentityAdmin,
    fake_storage: FakeStorage,
    fake_queue: FakeJobQueue,
    db_sessionmaker: async_sessionmaker[AsyncSession],
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    vacancy_id = await _open_vacancy(client, env)
    candidate_id = await _register_candidate(client, env, vacancy_id)

    # Encolar análisis sin CV → 404.
    no_cv = await client.post(
        f"/api/v1/candidates/{candidate_id}/ai-analysis", headers=_auth(env.rh_token)
    )
    assert no_cv.status_code == 404

    uploaded = await client.post(
        f"/api/v1/candidates/{candidate_id}/documents",
        files={"file": ("cv.pdf", b"%PDF-1.7 cv de carla", "application/pdf")},
        data={"doc_type": "cv"},
        headers=_auth(env.rh_token),
    )
    assert uploaded.status_code == 201, uploaded.text
    assert (
        "analyze_candidate_cv",
        {"tenant_id": env.tenant_id, "candidate_id": candidate_id},
    ) in fake_queue.jobs

    # Re-encolar manualmente ahora sí funciona.
    requeued = await client.post(
        f"/api/v1/candidates/{candidate_id}/ai-analysis", headers=_auth(env.rh_token)
    )
    assert requeued.status_code == 202

    # Corrida del worker con LLM fake: llena los campos IA del candidato.
    fake_llm = FakeLLM([CV_ANALYSIS_RESPONSE])
    ok = await _run_in_tenant(
        db_sessionmaker,
        env.tenant_id,
        lambda s: run_cv_analysis(
            s,
            fake_storage,
            fake_llm,
            tenant_id=UUID(env.tenant_id),
            candidate_id=UUID(candidate_id),
        ),
    )
    assert ok is True
    assert fake_llm.calls[0]["document_pdf"] == b"%PDF-1.7 cv de carla"

    candidate = await client.get(
        f"/api/v1/candidates/{candidate_id}", headers=_auth(env.rh_token)
    )
    candidate_json = candidate.json()
    assert float(candidate_json["ai_match_score"]) == 85.5
    assert candidate_json["ai_match_explanation"] == CV_ANALYSIS_RESPONSE["match_explanation"]
    assert candidate_json["ai_summary"]["criteria_breakdown"] == CV_ANALYSIS_RESPONSE["criteria_breakdown"]
    assert candidate_json["ai_summary"]["comparison"]["matched_technologies"] == ["python", "fastapi", "postgresql"]
    assert candidate_json["ai_summary"]["notes_considered"] == 0

    # Consumo IA del tenant (solo tenant_admin).
    usage_denied = await client.get("/api/v1/ai/usage", headers=_auth(env.rh_token))
    assert usage_denied.status_code == 403
    usage = await client.get("/api/v1/ai/usage", headers=_auth(env.admin_token))
    assert usage.status_code == 200, usage.text
    by_op = {row["operation"]: row for row in usage.json()}
    assert by_op["cv_analysis"]["calls"] == 1
    assert by_op["cv_analysis"]["input_tokens"] == 100


async def test_ai_analysis_workflow_block_waits_and_completes(
    client: AsyncClient,
    make_token: TokenFactory,
    fake_identity: FakeIdentityAdmin,
    fake_storage: FakeStorage,
    db_sessionmaker: async_sessionmaker[AsyncSession],
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    template = await client.post(
        "/api/v1/workflow-templates", json={"name": "Con análisis IA"},
        headers=_auth(env.admin_token),
    )
    template_id = template.json()["id"]
    blocks = await client.put(
        f"/api/v1/workflow-templates/{template_id}/blocks",
        json={
            "blocks": [
                {
                    "block_type": "ai_analysis",
                    "execution_mode": "automatic",
                    "name": "Análisis IA",
                    "config": {"min_match_score": 70},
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
    await client.post(
        f"/api/v1/workflow-templates/{template_id}/publish", headers=_auth(env.admin_token)
    )
    vacancy_id = await _open_vacancy(client, env, {"workflow_template_id": template_id})
    candidate_id = await _register_candidate(client, env, vacancy_id)

    # El paso automático ai_analysis espera a su ejecutor (sin score aún).
    workflow = await client.get(
        f"/api/v1/candidates/{candidate_id}/workflow", headers=_auth(env.rh_token)
    )
    assert workflow.json()["steps"][0]["status"] == "active"

    await client.post(
        f"/api/v1/candidates/{candidate_id}/documents",
        files={"file": ("cv.pdf", b"%PDF-1.7 cv", "application/pdf")},
        data={"doc_type": "cv"},
        headers=_auth(env.rh_token),
    )
    fake_llm = FakeLLM([CV_ANALYSIS_RESPONSE])
    ok = await _run_in_tenant(
        db_sessionmaker,
        env.tenant_id,
        lambda s: run_cv_analysis(
            s,
            fake_storage,
            fake_llm,
            tenant_id=UUID(env.tenant_id),
            candidate_id=UUID(candidate_id),
        ),
    )
    assert ok is True

    # 85.5 ≥ 70: el paso se completó y encadenó a la entrevista.
    workflow = await client.get(
        f"/api/v1/candidates/{candidate_id}/workflow", headers=_auth(env.rh_token)
    )
    steps = workflow.json()["steps"]
    assert steps[0]["status"] == "completed"
    assert steps[1]["status"] == "active"
    candidate = await client.get(
        f"/api/v1/candidates/{candidate_id}", headers=_auth(env.rh_token)
    )
    assert candidate.json()["state"] == "hr_interview"
