"""Entrypoint único de despliegue: migraciones + aprovisionamiento de
Keycloak (roles/usuarios demo) + seed de datos. Reemplaza el flujo manual de
importar infra/keycloak/realm-export.json a mano en cualquier entorno donde
Keycloak no arranca con --import-realm (Railway).

Idempotente: seguro de correr en cada boot del contenedor.

Ejecutar: python -m app.deploy_railway
"""

import asyncio
import subprocess
import sys

import structlog

from app.core.logging import configure_logging
from app.db.keycloak_bootstrap import bootstrap_keycloak
from app.db.seed import DEMO_TENANT_ID, seed

logger = structlog.get_logger(__name__)


def _run_migrations() -> None:
    result = subprocess.run(["alembic", "upgrade", "head"])
    if result.returncode != 0:
        sys.exit(result.returncode)


async def _main() -> None:
    configure_logging()
    _run_migrations()
    await bootstrap_keycloak(str(DEMO_TENANT_ID))
    await seed()


if __name__ == "__main__":
    asyncio.run(_main())
