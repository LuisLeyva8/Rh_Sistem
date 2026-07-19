"""Fase 10: proctoring del examen en el portal (eventos, evidencia, índice
de integridad) y OCR de exámenes escaneados (Claude vision fake)."""
from uuid import UUID

from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.exams.ocr import run_exam_ocr
from app.modules.proctoring.service import run_video_consolidation
from app.modules.proctoring.verification import run_face_verification
from tests.conftest import TokenFactory
from tests.integration.conftest import FakeIdentityAdmin, FakeJobQueue, FakeLLM, FakeStorage
from tests.integration.test_exams_ai_api import (
    GENERATED_MC_ONLY,
    _assign_and_exchange_exam,
    _generated_exam,
)
from tests.integration.test_psychometrics_portal_api import (
    _assign_and_exchange,
    _open_vacancy,
    _register_candidate,
    _tenant_test,
)
from tests.integration.test_vacancies_candidates_api import _auth, _setup_env


async def test_proctoring_session_events_and_integrity(
    client: AsyncClient,
    make_token: TokenFactory,
    fake_identity: FakeIdentityAdmin,
    fake_storage: FakeStorage,
    db_sessionmaker: async_sessionmaker[AsyncSession],
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    vacancy_id = await _open_vacancy(client, env)
    candidate_id = await _register_candidate(client, env, vacancy_id)
    exam_id = await _generated_exam(client, env, vacancy_id, db_sessionmaker, GENERATED_MC_ONLY)
    _, jwt_token = await _assign_and_exchange_exam(client, env, candidate_id, exam_id)

    # Iniciar sesión; doble inicio → 409.
    started = await client.post(
        "/api/v1/candidate-portal/proctoring/start", headers=_auth(jwt_token)
    )
    assert started.status_code == 201, started.text
    session_id = started.json()["id"]
    duplicate = await client.post(
        "/api/v1/candidate-portal/proctoring/start", headers=_auth(jwt_token)
    )
    assert duplicate.status_code == 409

    # Eventos: severidad la fija el backend (tab_switch=medium, face_missing=high).
    reported = await client.post(
        "/api/v1/candidate-portal/proctoring/events",
        json={"events": ["tab_switch", "face_missing"]},
        headers=_auth(jwt_token),
    )
    assert reported.status_code == 200, reported.text
    severities = {e["event_type"]: e["severity"] for e in reported.json()}
    assert severities == {"tab_switch": "medium", "face_missing": "high"}
    event_id = reported.json()[1]["id"]

    # Evidencia PNG al evento; tipo no permitido → 400.
    evidence = await client.post(
        f"/api/v1/candidate-portal/proctoring/events/{event_id}/evidence",
        files={"file": ("frame.png", b"\x89PNG fake", "image/png")},
        headers=_auth(jwt_token),
    )
    assert evidence.status_code == 200, evidence.text
    assert evidence.json()["evidence_object_key"] is not None
    bad_type = await client.post(
        f"/api/v1/candidate-portal/proctoring/events/{event_id}/evidence",
        files={"file": ("x.gif", b"GIF89a", "image/gif")},
        headers=_auth(jwt_token),
    )
    assert bad_type.status_code == 400

    # Enviar el examen cierra la sesión y congela la integridad:
    # 100 - 5 (medium) - 12 (high) = 83.
    submitted = await client.post(
        "/api/v1/candidate-portal/technical-exam/answers",
        json={"answers": {"1": "a", "2": "a"}},
        headers=_auth(jwt_token),
    )
    assert submitted.status_code == 200, submitted.text

    sessions = await client.get(
        f"/api/v1/candidates/{candidate_id}/proctoring", headers=_auth(env.rh_token)
    )
    assert sessions.status_code == 200, sessions.text
    assert sessions.json()[0]["id"] == session_id
    assert sessions.json()[0]["status"] == "completed"
    assert float(sessions.json()[0]["integrity_score"]) == 83.0

    detail = await client.get(
        f"/api/v1/proctoring/sessions/{session_id}", headers=_auth(env.rh_token)
    )
    assert detail.status_code == 200, detail.text
    assert len(detail.json()["events"]) == 2
    assert detail.json()["live_integrity_score"] == 83.0

    evidence_url = await client.get(
        f"/api/v1/proctoring/events/{event_id}/evidence", headers=_auth(env.rh_token)
    )
    assert evidence_url.status_code == 200
    assert evidence_url.json()["url"].startswith("http://fake-storage/")

    # Con el examen enviado ya no se reportan eventos.
    late = await client.post(
        "/api/v1/candidate-portal/proctoring/events",
        json={"events": ["paste"]},
        headers=_auth(jwt_token),
    )
    assert late.status_code == 409


async def test_proctoring_video_segments_psychometric_and_consolidation(
    client: AsyncClient,
    make_token: TokenFactory,
    fake_identity: FakeIdentityAdmin,
    fake_storage: FakeStorage,
    fake_queue: FakeJobQueue,
    db_sessionmaker: async_sessionmaker[AsyncSession],
) -> None:
    """Proctoring ahora también aplica a la prueba psicométrica (antes solo
    examen técnico) y el video grabado en pedazos se consolida al cerrar la
    sesión (enviar la prueba)."""
    env = await _setup_env(client, make_token, fake_identity)
    vacancy_id = await _open_vacancy(client, env)
    candidate_id = await _register_candidate(client, env, vacancy_id)
    test_id = await _tenant_test(client, env)
    result_id, jwt_token = await _assign_and_exchange(client, env, candidate_id, test_id)

    started = await client.post(
        "/api/v1/candidate-portal/proctoring/start", headers=_auth(jwt_token)
    )
    assert started.status_code == 201, started.text
    session_id = started.json()["id"]

    recording_id = "11111111-1111-1111-1111-111111111111"
    # MediaRecorder.mimeType real siempre trae parámetros de codec (ej.
    # "video/webm;codecs=vp9,opus") — se manda así en al menos un chunk
    # para blindar contra la comparación estricta que rechazaba esto.
    content_types = ["video/webm;codecs=vp9,opus", "video/webm"]
    for sequence in range(2):
        uploaded = await client.post(
            "/api/v1/candidate-portal/proctoring/events/video-segments",
            data={"recording_id": recording_id, "sequence_number": str(sequence)},
            files={"file": (f"{sequence}.webm", f"chunk-{sequence}".encode(), content_types[sequence])},
            headers=_auth(jwt_token),
        )
        assert uploaded.status_code == 204, uploaded.text

    # Enviar la prueba psicométrica cierra la sesión de proctoring (antes
    # solo pasaba con el examen técnico) y encola la consolidación del video.
    submitted = await client.post(
        "/api/v1/candidate-portal/psychometric/answers",
        json={"answers": {"1": "b", "2": "c"}},
        headers=_auth(jwt_token),
    )
    assert submitted.status_code == 200, submitted.text
    assert (
        "consolidate_proctoring_video",
        {"tenant_id": env.tenant_id, "session_id": session_id},
    ) in fake_queue.jobs

    sessions = await client.get(
        f"/api/v1/candidates/{candidate_id}/proctoring", headers=_auth(env.rh_token)
    )
    assert sessions.json()[0]["video_status"] == "consolidating"
    assert sessions.json()[0]["psychometric_result_id"] == result_id
    assert sessions.json()[0]["exam_result_id"] is None

    # Corrida del worker: concatena los pedazos en un solo .webm por
    # recording_id (son fragmentos de una misma grabación continua).
    async with db_sessionmaker() as session, session.begin():
        await session.execute(
            text("SELECT set_config('app.current_tenant', :tenant_id, true)"),
            {"tenant_id": env.tenant_id},
        )
        ok = await run_video_consolidation(
            session, fake_storage, tenant_id=UUID(env.tenant_id), session_id=UUID(session_id)
        )
    assert ok is True

    sessions = await client.get(
        f"/api/v1/candidates/{candidate_id}/proctoring", headers=_auth(env.rh_token)
    )
    assert sessions.json()[0]["video_status"] == "ready"

    videos = await client.get(
        f"/api/v1/proctoring/sessions/{session_id}/videos", headers=_auth(env.rh_token)
    )
    assert videos.status_code == 200, videos.text
    entries = videos.json()["videos"]
    assert len(entries) == 1
    assert entries[0]["url"].startswith("http://fake-storage/")
    assert entries[0]["recording_id"] == recording_id
    assert entries[0]["started_at"] <= entries[0]["ended_at"]


async def test_multiple_faces_evidence_triggers_ai_verification(
    client: AsyncClient,
    make_token: TokenFactory,
    fake_identity: FakeIdentityAdmin,
    fake_storage: FakeStorage,
    fake_queue: FakeJobQueue,
    db_sessionmaker: async_sessionmaker[AsyncSession],
) -> None:
    """El cliente (MediaPipe) no es confiable: subir evidencia de
    `multiple_faces` encola una verificación IA que puede corregir la
    severidad — incluso después de que la sesión ya se cerró."""
    env = await _setup_env(client, make_token, fake_identity)
    vacancy_id = await _open_vacancy(client, env)
    candidate_id = await _register_candidate(client, env, vacancy_id)
    exam_id = await _generated_exam(client, env, vacancy_id, db_sessionmaker, GENERATED_MC_ONLY)
    _, jwt_token = await _assign_and_exchange_exam(client, env, candidate_id, exam_id)

    started = await client.post(
        "/api/v1/candidate-portal/proctoring/start", headers=_auth(jwt_token)
    )
    session_id = started.json()["id"]

    reported = await client.post(
        "/api/v1/candidate-portal/proctoring/events",
        json={"events": ["multiple_faces"]},
        headers=_auth(jwt_token),
    )
    event_id = reported.json()[0]["id"]
    assert reported.json()[0]["severity"] == "high"

    evidence = await client.post(
        f"/api/v1/candidate-portal/proctoring/events/{event_id}/evidence",
        files={"file": ("frame.jpg", b"\xff\xd8 fake jpeg", "image/jpeg")},
        headers=_auth(jwt_token),
    )
    assert evidence.status_code == 200, evidence.text
    assert (
        "verify_face_evidence",
        {"tenant_id": env.tenant_id, "event_id": event_id},
    ) in fake_queue.jobs

    # Cerrar el examen congela la integridad con el severity original (high).
    submitted = await client.post(
        "/api/v1/candidate-portal/technical-exam/answers",
        json={"answers": {"1": "a", "2": "a"}},
        headers=_auth(jwt_token),
    )
    assert submitted.status_code == 200, submitted.text
    sessions = await client.get(
        f"/api/v1/candidates/{candidate_id}/proctoring", headers=_auth(env.rh_token)
    )
    assert float(sessions.json()[0]["integrity_score"]) == 88.0  # 100 - 12 (high)

    # El worker corre después: la IA solo ve 1 rostro → falso positivo, baja
    # a "low" y la integridad ya congelada se recalcula (100 - 2).
    fake_llm = FakeLLM([{"face_count": 1}])
    async with db_sessionmaker() as session, session.begin():
        await session.execute(
            text("SELECT set_config('app.current_tenant', :tenant_id, true)"),
            {"tenant_id": env.tenant_id},
        )
        ok = await run_face_verification(
            session,
            fake_storage,
            fake_llm,
            tenant_id=UUID(env.tenant_id),
            event_id=UUID(event_id),
        )
    assert ok is True
    assert fake_llm.calls[0]["image"] == b"\xff\xd8 fake jpeg"

    detail = await client.get(
        f"/api/v1/proctoring/sessions/{session_id}", headers=_auth(env.rh_token)
    )
    assert detail.json()["events"][0]["severity"] == "low"
    assert detail.json()["events"][0]["details"]["face_verification"]["face_count"] == 1

    sessions = await client.get(
        f"/api/v1/candidates/{candidate_id}/proctoring", headers=_auth(env.rh_token)
    )
    assert float(sessions.json()[0]["integrity_score"]) == 98.0  # 100 - 2 (low), recalculado

    usage = await client.get("/api/v1/ai/usage", headers=_auth(env.admin_token))
    by_op = {row["operation"]: row for row in usage.json()}
    assert by_op["face_verification"]["calls"] == 1


async def test_exam_scan_ocr_flow(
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
    exam_id = await _generated_exam(client, env, vacancy_id, db_sessionmaker, GENERATED_MC_ONLY)

    assigned = await client.post(
        f"/api/v1/candidates/{candidate_id}/technical-exams",
        json={"exam_id": exam_id},
        headers=_auth(env.rh_token),
    )
    result_id = assigned.json()["result_id"]

    # Subir escaneo PDF → 202 y job de OCR encolado.
    uploaded = await client.post(
        f"/api/v1/candidates/{candidate_id}/technical-exams/{result_id}/scan",
        files={"file": ("examen.pdf", b"%PDF-1.7 examen en papel", "application/pdf")},
        headers=_auth(env.rh_token),
    )
    assert uploaded.status_code == 202, uploaded.text
    assert (
        "ocr_exam_scan",
        {"tenant_id": env.tenant_id, "result_id": result_id},
    ) in fake_queue.jobs

    # Corrida del worker: OCR extrae respuestas (1 correcta, 1 incorrecta) y
    # como el examen es solo MC, se califica sin segunda llamada al LLM.
    fake_llm = FakeLLM(
        [
            {
                "answers": [
                    {"question_id": 1, "answer": "a"},
                    {"question_id": 2, "answer": "b"},
                ]
            }
        ]
    )
    async with db_sessionmaker() as session, session.begin():
        await session.execute(
            text("SELECT set_config('app.current_tenant', :tenant_id, true)"),
            {"tenant_id": env.tenant_id},
        )
        ok = await run_exam_ocr(
            session,
            fake_storage,
            fake_llm,
            tenant_id=UUID(env.tenant_id),
            result_id=UUID(result_id),
        )
    assert ok is True
    assert len(fake_llm.calls) == 1  # solo el OCR; MC se calificó determinista
    assert fake_llm.calls[0]["document_pdf"] == b"%PDF-1.7 examen en papel"

    results = await client.get(
        f"/api/v1/candidates/{candidate_id}/technical-exams", headers=_auth(env.rh_token)
    )
    graded = results.json()[0]
    assert graded["status"] == "graded"
    assert float(graded["score"]) == 50.0

    usage = await client.get("/api/v1/ai/usage", headers=_auth(env.admin_token))
    by_op = {row["operation"]: row for row in usage.json()}
    assert by_op["exam_ocr"]["calls"] == 1
    assert "exam_grading" not in by_op


async def test_exam_scan_ocr_incomplete_keeps_pending(
    client: AsyncClient,
    make_token: TokenFactory,
    fake_identity: FakeIdentityAdmin,
    fake_storage: FakeStorage,
    db_sessionmaker: async_sessionmaker[AsyncSession],
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    vacancy_id = await _open_vacancy(client, env)
    candidate_id = await _register_candidate(client, env, vacancy_id)
    exam_id = await _generated_exam(client, env, vacancy_id, db_sessionmaker, GENERATED_MC_ONLY)
    assigned = await client.post(
        f"/api/v1/candidates/{candidate_id}/technical-exams",
        json={"exam_id": exam_id},
        headers=_auth(env.rh_token),
    )
    result_id = assigned.json()["result_id"]
    await client.post(
        f"/api/v1/candidates/{candidate_id}/technical-exams/{result_id}/scan",
        files={"file": ("examen.jpg", b"\xff\xd8 jpeg", "image/jpeg")},
        headers=_auth(env.rh_token),
    )

    # OCR solo legible la pregunta 1: respuestas incompletas → sigue pending.
    fake_llm = FakeLLM([{"answers": [{"question_id": 1, "answer": "a"}]}])
    async with db_sessionmaker() as session, session.begin():
        await session.execute(
            text("SELECT set_config('app.current_tenant', :tenant_id, true)"),
            {"tenant_id": env.tenant_id},
        )
        ok = await run_exam_ocr(
            session,
            fake_storage,
            fake_llm,
            tenant_id=UUID(env.tenant_id),
            result_id=UUID(result_id),
        )
    assert ok is False
    assert fake_llm.calls[0]["image"] == b"\xff\xd8 jpeg"

    results = await client.get(
        f"/api/v1/candidates/{candidate_id}/technical-exams", headers=_auth(env.rh_token)
    )
    assert results.json()[0]["status"] == "pending"
