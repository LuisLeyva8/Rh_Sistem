"""Seed de desarrollo: plan Starter, tenant demo y perfiles de negocio para
los usuarios de prueba importados en Keycloak (tenantadmin, rh1).

Ejecutar: python -m app.db.seed  (requiere Postgres y Keycloak arriba)
"""
import asyncio
from uuid import UUID

import structlog
from sqlalchemy import select, text

from app.core.keycloak_admin import get_keycloak_admin
from app.core.logging import configure_logging
from app.core.security.keycloak import Role
from app.db.session import dispose_engine, get_sessionmaker
from app.modules.tenants.models import SubscriptionPlan, Tenant
from app.modules.users.models import AppUser

logger = structlog.get_logger(__name__)

DEMO_TENANT_ID = UUID("00000000-0000-0000-0000-000000000001")

DEMO_USERS: list[tuple[str, Role]] = [
    ("tenantadmin", Role.TENANT_ADMIN),
    ("rh1", Role.RH),
]


async def seed() -> None:
    configure_logging()
    identity = get_keycloak_admin()

    async with get_sessionmaker()() as session, session.begin():
        await session.execute(text("SELECT set_config('app.bypass_rls', 'on', true)"))

        plan = await session.scalar(
            select(SubscriptionPlan).where(SubscriptionPlan.name == "Starter")
        )
        if plan is None:
            plan = SubscriptionPlan(
                name="Starter",
                description="Plan inicial de desarrollo",
                limits={"max_users": 10, "max_vacancies": 20, "ai_tokens_month": 1_000_000},
            )
            session.add(plan)
            await session.flush()
            logger.info("seed_plan_created", plan_id=str(plan.id))

        tenant = await session.get(Tenant, DEMO_TENANT_ID)
        if tenant is None:
            tenant = Tenant(id=DEMO_TENANT_ID, name="Empresa Demo", plan_id=plan.id)
            session.add(tenant)
            await session.flush()
            logger.info("seed_tenant_created", tenant_id=str(DEMO_TENANT_ID))

        for username, role in DEMO_USERS:
            kc_user = await identity.get_user_by_username(username)
            if kc_user is None:
                logger.warning("seed_keycloak_user_missing", username=username)
                continue
            existing = await session.scalar(
                select(AppUser).where(AppUser.keycloak_sub == UUID(kc_user["id"]))
            )
            if existing is not None:
                continue
            full_name = f"{kc_user.get('firstName', '')} {kc_user.get('lastName', '')}".strip()
            session.add(
                AppUser(
                    keycloak_sub=UUID(kc_user["id"]),
                    tenant_id=DEMO_TENANT_ID,
                    email=kc_user["email"],
                    full_name=full_name,
                    role=role,
                )
            )
            logger.info("seed_user_created", username=username, role=role.value)

    await dispose_engine()
    logger.info("seed_done")


if __name__ == "__main__":
    asyncio.run(seed())
