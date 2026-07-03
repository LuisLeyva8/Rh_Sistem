import asyncio
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context
from app.core.config import get_settings
from app.db.base import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Migraciones con el rol dueño del esquema (DDL); la app usa un rol sin
# privilegios sujeto a RLS.
_settings = get_settings()
config.set_main_option("sqlalchemy.url", _settings.database_admin_url or _settings.database_url)

# Importar aquí los models.py de cada módulo para que autogenerate los vea.
from app.modules.candidate_portal import models as _portal_models  # noqa: E402,F401
from app.modules.candidates import models as _candidates_models  # noqa: E402,F401
from app.modules.documents import models as _documents_models  # noqa: E402,F401
from app.modules.psychometrics import models as _psychometrics_models  # noqa: E402,F401
from app.modules.rules import models as _rules_models  # noqa: E402,F401
from app.modules.tenants import models as _tenants_models  # noqa: E402,F401
from app.modules.users import models as _users_models  # noqa: E402,F401
from app.modules.vacancies import models as _vacancies_models  # noqa: E402,F401
from app.modules.workflows import models as _workflows_models  # noqa: E402,F401

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
