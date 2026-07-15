"""Fase 8: plantillas de mensaje, outbox del expediente y ejecutores reales
(bloque `send_message` del workflow y acción `send_message` de reglas)."""
from typing import Any
from uuid import UUID

from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.messaging.delivery import deliver_queued
from app.modules.workflows.blocks import MessageChannel
from tests.conftest import TokenFactory
from tests.integration.conftest import FakeIdentityAdmin
from tests.integration.test_psychometrics_portal_api import (
    _open_vacancy,
    _register_candidate,
)
from tests.integration.test_vacancies_candidates_api import Env, _auth, _setup_env

WELCOME_TEMPLATE: dict[str, Any] = {
    "code": "bienvenida",
    "name": "Bienvenida al proceso",
    "channel": "email",
    "subject": "Tu proceso en $vacancy_title",
    "body": "Hola $candidate_name, tu enlace es: $magic_link",
}


class FakeSender:
    def __init__(self, fail_recipients: set[str] | None = None) -> None:
        self.sent: list[dict[str, Any]] = []
        self._fail = fail_recipients or set()

    async def send(
        self,
        *,
        channel: MessageChannel,
        recipient: str,
        subject: str | None,
        body: str,
        html_body: str | None = None,
        from_name: str | None = None,
    ) -> None:
        if recipient in self._fail:
            raise ConnectionError("smtp down")
        self.sent.append(
            {
                "channel": channel.value,
                "recipient": recipient,
                "subject": subject,
                "body": body,
                "html_body": html_body,
                "from_name": from_name,
            }
        )


async def _deliver(
    db_sessionmaker: async_sessionmaker[AsyncSession], env: Env, sender: FakeSender
) -> int:
    async with db_sessionmaker() as session, session.begin():
        await session.execute(
            text("SELECT set_config('app.current_tenant', :tenant_id, true)"),
            {"tenant_id": env.tenant_id},
        )
        return await deliver_queued(session, sender, UUID(env.tenant_id))


async def test_templates_crud_and_manual_send_with_delivery(
    client: AsyncClient,
    make_token: TokenFactory,
    fake_identity: FakeIdentityAdmin,
    db_sessionmaker: async_sessionmaker[AsyncSession],
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    vacancy_id = await _open_vacancy(client, env)
    candidate_id = await _register_candidate(client, env, vacancy_id)

    # RH no crea plantillas; tenant_admin sí. Código duplicado → 409.
    denied = await client.post(
        "/api/v1/message-templates", json=WELCOME_TEMPLATE, headers=_auth(env.rh_token)
    )
    assert denied.status_code == 403
    created = await client.post(
        "/api/v1/message-templates", json=WELCOME_TEMPLATE, headers=_auth(env.admin_token)
    )
    assert created.status_code == 201, created.text
    assert created.json()["design"] == "classic"
    duplicate = await client.post(
        "/api/v1/message-templates", json=WELCOME_TEMPLATE, headers=_auth(env.admin_token)
    )
    assert duplicate.status_code == 409

    listing = await client.get("/api/v1/message-templates", headers=_auth(env.rh_token))
    assert len(listing.json()) == 1

    # Envío manual desde plantilla con variables extra (ej. enlace mágico).
    queued = await client.post(
        f"/api/v1/candidates/{candidate_id}/messages",
        json={
            "template_code": "bienvenida",
            "variables": {"magic_link": "http://localhost:5173/portal/tok123"},
        },
        headers=_auth(env.rh_token),
    )
    assert queued.status_code == 202, queued.text
    assert queued.json()["status"] == "queued"
    assert queued.json()["recipient"] == "carla@mail.com"
    assert queued.json()["subject"] == "Tu proceso en Backend Developer"
    assert queued.json()["body"] == (
        "Hola Carla Candidata, tu enlace es: http://localhost:5173/portal/tok123"
    )

    # Ad-hoc sin plantilla; canal whatsapp sin teléfono → 400.
    adhoc = await client.post(
        f"/api/v1/candidates/{candidate_id}/messages",
        json={"channel": "email", "body": "Recordatorio: sube tu CV"},
        headers=_auth(env.rh_token),
    )
    assert adhoc.status_code == 202
    no_phone = await client.post(
        f"/api/v1/candidates/{candidate_id}/messages",
        json={"channel": "whatsapp", "body": "Hola"},
        headers=_auth(env.rh_token),
    )
    assert no_phone.status_code == 400

    # Entrega del outbox (cron del worker, aquí con sender fake).
    sender = FakeSender()
    delivered = await _deliver(db_sessionmaker, env, sender)
    assert delivered == 2
    assert len(sender.sent) == 2

    # El enlace mágico se convierte en botón dentro del HTML de marca del tenant.
    templated = next(m for m in sender.sent if "tu enlace es" in m["body"])
    assert templated["html_body"] is not None
    assert 'href="http://localhost:5173/portal/tok123"' in templated["html_body"]
    assert "RH-Talent.net" not in templated["html_body"]

    expediente = await client.get(
        f"/api/v1/candidates/{candidate_id}/messages", headers=_auth(env.rh_token)
    )
    statuses = {m["status"] for m in expediente.json()}
    assert statuses == {"sent"}
    assert all(m["sent_at"] is not None for m in expediente.json())


async def test_failed_delivery_marks_message(
    client: AsyncClient,
    make_token: TokenFactory,
    fake_identity: FakeIdentityAdmin,
    db_sessionmaker: async_sessionmaker[AsyncSession],
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    vacancy_id = await _open_vacancy(client, env)
    candidate_id = await _register_candidate(client, env, vacancy_id)

    await client.post(
        f"/api/v1/candidates/{candidate_id}/messages",
        json={"channel": "email", "body": "Hola"},
        headers=_auth(env.rh_token),
    )
    sender = FakeSender(fail_recipients={"carla@mail.com"})
    delivered = await _deliver(db_sessionmaker, env, sender)
    assert delivered == 0

    expediente = await client.get(
        f"/api/v1/candidates/{candidate_id}/messages", headers=_auth(env.rh_token)
    )
    assert expediente.json()[0]["status"] == "failed"
    assert "smtp down" in expediente.json()[0]["error"]


async def test_workflow_send_message_block_queues_message(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    await client.post(
        "/api/v1/message-templates", json=WELCOME_TEMPLATE, headers=_auth(env.admin_token)
    )
    template = await client.post(
        "/api/v1/workflow-templates", json={"name": "Con mensaje"},
        headers=_auth(env.admin_token),
    )
    template_id = template.json()["id"]
    blocks = await client.put(
        f"/api/v1/workflow-templates/{template_id}/blocks",
        json={
            "blocks": [
                {
                    "block_type": "send_message",
                    "execution_mode": "automatic",
                    "name": "Bienvenida",
                    "config": {"channel": "email", "template_code": "bienvenida"},
                },
                {"block_type": "cv_reception", "execution_mode": "manual", "name": "CV"},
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

    # El bloque automático encoló el mensaje (trigger workflow) y el
    # candidato quedó invited; el paso se completó y el CV quedó activo.
    expediente = await client.get(
        f"/api/v1/candidates/{candidate_id}/messages", headers=_auth(env.rh_token)
    )
    assert len(expediente.json()) == 1
    assert expediente.json()[0]["trigger"] == "workflow"
    assert expediente.json()[0]["status"] == "queued"
    candidate = await client.get(
        f"/api/v1/candidates/{candidate_id}", headers=_auth(env.rh_token)
    )
    assert candidate.json()["state"] == "invited"
    workflow = await client.get(
        f"/api/v1/candidates/{candidate_id}/workflow", headers=_auth(env.rh_token)
    )
    assert workflow.json()["steps"][0]["status"] == "completed"
    assert workflow.json()["steps"][1]["status"] == "active"


async def test_workflow_send_message_missing_template_does_not_break(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    template = await client.post(
        "/api/v1/workflow-templates", json={"name": "Plantilla rota"},
        headers=_auth(env.admin_token),
    )
    template_id = template.json()["id"]
    await client.put(
        f"/api/v1/workflow-templates/{template_id}/blocks",
        json={
            "blocks": [
                {
                    "block_type": "send_message",
                    "execution_mode": "automatic",
                    "name": "Bienvenida",
                    "config": {"channel": "email", "template_code": "no-existe"},
                },
                {"block_type": "cv_reception", "execution_mode": "manual", "name": "CV"},
            ]
        },
        headers=_auth(env.admin_token),
    )
    await client.post(
        f"/api/v1/workflow-templates/{template_id}/publish", headers=_auth(env.admin_token)
    )
    vacancy_id = await _open_vacancy(client, env, {"workflow_template_id": template_id})
    candidate_id = await _register_candidate(client, env, vacancy_id)

    # Sin plantilla: el flujo no se rompe, el paso queda anotado y no hay
    # mensaje en el expediente.
    workflow = await client.get(
        f"/api/v1/candidates/{candidate_id}/workflow", headers=_auth(env.rh_token)
    )
    steps = workflow.json()["steps"]
    assert steps[0]["status"] == "completed"
    assert "no encolado" in steps[0]["comment"]
    expediente = await client.get(
        f"/api/v1/candidates/{candidate_id}/messages", headers=_auth(env.rh_token)
    )
    assert expediente.json() == []


async def test_rule_send_message_action(
    client: AsyncClient, make_token: TokenFactory, fake_identity: FakeIdentityAdmin
) -> None:
    env = await _setup_env(client, make_token, fake_identity)
    await client.post(
        "/api/v1/message-templates", json=WELCOME_TEMPLATE, headers=_auth(env.admin_token)
    )
    rule = await client.post(
        "/api/v1/rules",
        json={
            "name": "Bienvenida al invitar",
            "event_type": "state_changed",
            "condition": {"field": "state", "op": "eq", "value": "invited"},
            "action": {
                "type": "send_message",
                "channel": "email",
                "template_code": "bienvenida",
            },
        },
        headers=_auth(env.admin_token),
    )
    assert rule.status_code == 201, rule.text
    rule_id = rule.json()["id"]

    vacancy_id = await _open_vacancy(client, env)
    candidate_id = await _register_candidate(client, env, vacancy_id)
    transition = await client.post(
        f"/api/v1/candidates/{candidate_id}/transition",
        json={"to_state": "invited", "comment": "Invitación manual"},
        headers=_auth(env.rh_token),
    )
    assert transition.status_code == 200, transition.text

    executions = await client.get(
        f"/api/v1/rules/{rule_id}/executions", headers=_auth(env.admin_token)
    )
    assert executions.json()[0]["outcome"] == "success"
    assert "queued via email" in executions.json()[0]["detail"]

    expediente = await client.get(
        f"/api/v1/candidates/{candidate_id}/messages", headers=_auth(env.rh_token)
    )
    assert len(expediente.json()) == 1
    assert expediente.json()[0]["trigger"] == "rule"
