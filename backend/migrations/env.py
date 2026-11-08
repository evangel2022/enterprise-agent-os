from __future__ import annotations

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool, text
from sqlalchemy.engine import URL, Connection
from sqlalchemy.ext.asyncio import async_engine_from_config, create_async_engine

from app.core.config import (
    TestMigrationSettings,
    get_migration_settings_for_alembic,
)
from app.domain.models import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

settings = get_migration_settings_for_alembic()
test_settings: TestMigrationSettings | None
if isinstance(settings, TestMigrationSettings):
    test_settings = settings
else:
    test_settings = None
    # Alembic's ConfigParser interpolates percent signs. SQLAlchemy URLs may
    # contain percent-encoded credentials, so escape them for the ini layer.
    config.set_main_option("sqlalchemy.url", settings.migration_database_url.replace("%", "%%"))
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    if test_settings is not None:
        raise RuntimeError("Offline Alembic mode is not allowed for the test harness")
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


async def _verify_test_database(connection: Connection, settings: TestMigrationSettings) -> None:
    row = (
        (
            await connection.execute(
                text(
                    """
                SELECT
                  current_database() AS database_name,
                  current_user AS current_user,
                  session_user AS session_user,
                  EXISTS (
                    SELECT 1
                    FROM public.eaos_test_run_marker
                    WHERE run_id = CAST(:run_id AS uuid)
                  ) AS marker_present
                """
                ),
                {"run_id": settings.target.run_id},
            )
        )
        .mappings()
        .one_or_none()
    )

    if row is None:
        raise RuntimeError("PostgreSQL test identity verification returned no row")
    if str(row["database_name"]) != settings.target.database:
        raise RuntimeError("PostgreSQL test database identity mismatch")
    if str(row["current_user"]) != settings.user:
        raise RuntimeError("PostgreSQL test migration role identity mismatch")
    if str(row["session_user"]) != settings.user:
        raise RuntimeError("PostgreSQL test migration session identity mismatch")
    if not bool(row["marker_present"]):
        raise RuntimeError("PostgreSQL test run marker is missing")


async def run_async_migrations() -> None:
    if test_settings is not None:
        url = URL.create(
            drivername="postgresql+asyncpg",
            username=test_settings.user,
            password=test_settings.password.get_secret_value(),
            host=test_settings.target.host,
            port=test_settings.target.port,
            database=test_settings.target.database,
        )
        connectable = create_async_engine(url, poolclass=pool.NullPool)
        async with connectable.connect() as connection:
            await _verify_test_database(connection, test_settings)
            # The verification SELECT opens SQLAlchemy's implicit transaction.
            # End it before Alembic opens its own context transaction; otherwise
            # the migration DDL is committed only in a nested transaction and is
            # rolled back when this connection closes.
            await connection.commit()
            await connection.run_sync(do_run_migrations)
        await connectable.dispose()
        return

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
