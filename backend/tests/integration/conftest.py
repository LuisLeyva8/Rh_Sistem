"""Fixtures de integración: Postgres real (compose expone :5432) + Keycloak falso.

Si Postgres no está disponible, los tests se saltan (permite correr la suite
unitaria sin docker).
"""
import socket
from collections.abc import AsyncIterator
from typing import Any
from uuid import UUID, uuid4

import asyncpg
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.keycloak_admin import get_keycloak_admin
from app.core.security.dependencies import CurrentTenantId
from app.core.storage import get_logos_storage, get_proctoring_storage, get_storage
from app.db.base import Base
from app.db.session import get_platform_session, get_tenant_scoped_session

# Registrar los modelos en Base.metadata antes de create_all.
from app.modules.ai import models as _ai_models  # noqa: F401
from app.modules.ai.llm import LLMResult
from app.modules.ai.queue import get_job_queue
from app.modules.analytics import models as _analytics_models  # noqa: F401
from app.modules.audit import models as _audit_models  # noqa: F401
from app.modules.candidate_portal import models as _portal_models  # noqa: F401
from app.modules.candidate_portal.security import CurrentCandidate, get_portal_session
from app.modules.candidates import models as _candidates_models  # noqa: F401
from app.modules.company_profile import models as _company_profile_models  # noqa: F401
from app.modules.documents import models as _documents_models  # noqa: F401
from app.modules.exams import models as _exams_models  # noqa: F401
from app.modules.interviews import models as _interviews_models  # noqa: F401
from app.modules.job_applications import models as _job_applications_models  # noqa: F401
from app.modules.messaging import models as _messaging_models  # noqa: F401
from app.modules.messaging.adapters import get_message_sender
from app.modules.proctoring import models as _proctoring_models  # noqa: F401
from app.modules.psychometrics import models as _psychometrics_models  # noqa: F401
from app.modules.rules import models as _rules_models  # noqa: F401
from app.modules.tenants import models as _tenants_models  # noqa: F401
from app.modules.users import models as _users_models  # noqa: F401
from app.modules.vacancies import models as _vacancies_models  # noqa: F401
from app.modules.workflows import models as _workflows_models  # noqa: F401

PG_HOST = "localhost"
PG_PORT = 5433  # puerto publicado por docker compose (5433 -> 5432 interno)
PG_USER = "rhconnect"
PG_PASSWORD = "rhconnect"
TEST_DB = "rhconnect_test"
TEST_DB_URL = f"postgresql+asyncpg://{PG_USER}:{PG_PASSWORD}@{PG_HOST}:{PG_PORT}/{TEST_DB}"

_db_prepared = False


def _postgres_reachable() -> bool:
    try:
        with socket.create_connection((PG_HOST, PG_PORT), timeout=1):
            return True
    except OSError:
        return False


@pytest.fixture(scope="session", autouse=True)
def _require_postgres() -> None:
    if not _postgres_reachable():
        pytest.skip("Postgres no disponible en localhost:5433 (levanta docker compose)")


@pytest.fixture
async def db_sessionmaker() -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    global _db_prepared
    if not _db_prepared:
        conn = await asyncpg.connect(
            host=PG_HOST, port=PG_PORT, user=PG_USER, password=PG_PASSWORD, database="postgres"
        )
        await conn.execute(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)")
        await conn.execute(f"CREATE DATABASE {TEST_DB}")
        await conn.close()

        setup_engine = create_async_engine(TEST_DB_URL)
        async with setup_engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        await setup_engine.dispose()
        _db_prepared = True

    engine = create_async_engine(TEST_DB_URL)
    async with engine.begin() as connection:
        await connection.execute(
            text(
                "TRUNCATE audit_log, proctoring_event, proctoring_session, "
                "candidate_ranking_snapshot, message, message_template, "
                "interview_evaluation, interview, "
                "tenant_usage_metric, exam_result, technical_exam, "
                "document, candidate_access_token, psychometric_result, "
                "psychometric_test, "
                "rule_execution_log, rule, workflow_instance_step, workflow_instance, "
                "workflow_template_block, workflow_template, "
                "candidate_note, candidate_state_history, candidate, "
                "job_application, tenant_public_profile, vacancy, "
                "app_user, tenant, subscription_plan CASCADE"
            )
        )
    maker = async_sessionmaker(engine, expire_on_commit=False)
    yield maker
    await engine.dispose()


class FakeIdentityAdmin:
    """Doble de Keycloak Admin API: registra llamadas, no toca la red."""

    def __init__(self) -> None:
        self.created: list[dict[str, Any]] = []
        self.deleted: list[str] = []
        self.enabled_calls: list[tuple[str, bool]] = []
        self.password_resets: list[tuple[str, str, bool]] = []
        self.profile_updates: list[dict[str, Any]] = []
        self.role_updates: list[tuple[str, str, str]] = []
        self.verify_password_result = True

    async def create_user(self, **kwargs: Any) -> str:
        user_id = str(uuid4())
        self.created.append({"id": user_id, **kwargs})
        return user_id

    async def set_user_enabled(self, user_id: str, enabled: bool) -> None:
        self.enabled_calls.append((user_id, enabled))

    async def verify_email(self, user_id: str) -> None:
        self.enabled_calls.append((user_id, True))

    async def reset_password(self, user_id: str, password: str, temporary: bool) -> None:
        self.password_resets.append((user_id, password, temporary))

    async def verify_password(self, username: str, password: str) -> bool:
        return self.verify_password_result

    async def delete_user(self, user_id: str) -> None:
        self.deleted.append(user_id)

    async def update_profile(
        self, user_id: str, *, email: str, first_name: str, last_name: str
    ) -> None:
        self.profile_updates.append(
            {"id": user_id, "email": email, "first_name": first_name, "last_name": last_name}
        )

    async def update_realm_role(self, user_id: str, *, old_role: str, new_role: str) -> None:
        self.role_updates.append((user_id, old_role, new_role))


@pytest.fixture
def fake_identity() -> FakeIdentityAdmin:
    return FakeIdentityAdmin()


class FakeStorage:
    """Doble del puerto de storage: objetos en memoria, sin MinIO real."""

    def __init__(self) -> None:
        self.objects: dict[str, tuple[bytes, str]] = {}

    async def put_object(self, key: str, data: bytes, content_type: str) -> None:
        self.objects[key] = (data, content_type)

    async def get_object(self, key: str) -> bytes:
        return self.objects[key][0]

    async def presigned_get_url(
        self, key: str, *, filename: str, expires_minutes: int = 15
    ) -> str:
        return f"http://fake-storage/{key}?filename={filename}"

    async def public_url(self, key: str) -> str:
        return f"http://fake-storage-public/{key}"

    async def remove_object(self, key: str) -> None:
        self.objects.pop(key, None)


@pytest.fixture
def fake_storage() -> FakeStorage:
    return FakeStorage()


class FakeMessageSender:
    """Doble del sender de mensajería: captura los envíos, no toca SMTP."""

    def __init__(self) -> None:
        self.sent: list[dict[str, Any]] = []

    async def send(
        self,
        *,
        channel: Any,
        recipient: str,
        subject: str | None,
        body: str,
        html_body: str | None = None,
        from_name: str | None = None,
    ) -> None:
        self.sent.append(
            {"channel": channel, "recipient": recipient, "subject": subject, "body": body}
        )


@pytest.fixture
def fake_message_sender() -> FakeMessageSender:
    return FakeMessageSender()


_current_message_sender: FakeMessageSender | None = None


@pytest.fixture(autouse=True)
def _expose_message_sender(fake_message_sender: FakeMessageSender) -> Any:
    """Espeja la instancia del test actual en un global de módulo: permite
    a helpers de otros archivos (ej. `_setup_env`) leer los correos
    capturados sin tener que declarar `fake_message_sender` en cada test que
    los usa transitivamente."""
    global _current_message_sender
    _current_message_sender = fake_message_sender
    yield
    _current_message_sender = None


def latest_message_sender() -> FakeMessageSender:
    assert _current_message_sender is not None, "fuera del ciclo de vida de un test"
    return _current_message_sender


def extract_verification_token(sender: FakeMessageSender, recipient: str) -> str:
    """Extrae el token de verificación del último correo capturado para
    `recipient` (el link es `...?token=<token>`, ver `verification.py`)."""
    message = next(m for m in reversed(sender.sent) if m["recipient"] == recipient)
    return message["body"].rsplit("token=", 1)[1].split()[0]


class FakeJobQueue:
    """Doble del puerto de cola arq: captura los jobs, no toca Redis."""

    def __init__(self) -> None:
        self.jobs: list[tuple[str, dict[str, Any]]] = []

    async def enqueue(self, job_name: str, **kwargs: Any) -> None:
        self.jobs.append((job_name, kwargs))


@pytest.fixture
def fake_queue() -> FakeJobQueue:
    return FakeJobQueue()


class FakeLLM:
    """Doble del puerto LLM: devuelve respuestas pre-cargadas en orden."""

    def __init__(self, responses: list[dict[str, Any]] | None = None) -> None:
        self.responses: list[dict[str, Any]] = list(responses or [])
        self.calls: list[dict[str, Any]] = []

    async def generate_structured(self, **kwargs: Any) -> LLMResult:
        self.calls.append(kwargs)
        return LLMResult(
            data=self.responses.pop(0), model="fake-model", input_tokens=100, output_tokens=50
        )


@pytest.fixture
def fake_llm() -> FakeLLM:
    return FakeLLM()


@pytest.fixture
def extra_overrides(
    db_sessionmaker: async_sessionmaker[AsyncSession],
    fake_identity: FakeIdentityAdmin,
    fake_storage: FakeStorage,
    fake_queue: FakeJobQueue,
    fake_message_sender: FakeMessageSender,
) -> dict[Any, Any]:
    async def _platform_session() -> AsyncIterator[AsyncSession]:
        async with db_sessionmaker() as session:
            async with session.begin():
                await session.execute(text("SELECT set_config('app.bypass_rls', 'on', true)"))
                yield session

    async def _tenant_scoped_session(tenant_id: CurrentTenantId) -> AsyncIterator[AsyncSession]:
        async with db_sessionmaker() as session:
            async with session.begin():
                await session.execute(
                    text("SELECT set_config('app.current_tenant', :tenant_id, true)"),
                    {"tenant_id": str(tenant_id)},
                )
                yield session

    async def _portal_session(auth: CurrentCandidate) -> AsyncIterator[AsyncSession]:
        async with db_sessionmaker() as session:
            async with session.begin():
                await session.execute(
                    text("SELECT set_config('app.current_tenant', :tenant_id, true)"),
                    {"tenant_id": str(auth.tenant_id)},
                )
                yield session

    return {
        get_platform_session: _platform_session,
        get_tenant_scoped_session: _tenant_scoped_session,
        get_portal_session: _portal_session,
        get_keycloak_admin: lambda: fake_identity,
        get_storage: lambda: fake_storage,
        get_proctoring_storage: lambda: fake_storage,
        get_logos_storage: lambda: fake_storage,
        get_job_queue: lambda: fake_queue,
        get_message_sender: lambda: fake_message_sender,
    }


def tenant_uuid(value: str) -> UUID:
    return UUID(value)
