"""Alembic environment.

Two things here are not boilerplate.

``import server.models`` registers all 31 tables. A ForeignKey string is
resolved against ``Base.metadata``, so a model file nobody imported does not
exist as far as autogenerate is concerned — and autogenerate would then
cheerfully propose dropping tables it cannot see.

``compare_type`` and ``render_as_batch`` stay off: this is PostgreSQL only,
and type comparison produces more noise than signal with DOMAINs.
"""

from __future__ import annotations

import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

import server.models  # noqa: F401 — registers every table
from server.core.base import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Environment wins over alembic.ini so the same file works in CI and locally.
if os.environ.get("DATABASE_URL"):
    config.set_main_option("sqlalchemy.url", os.environ["DATABASE_URL"])

target_metadata = Base.metadata


def include_object(obj, name, type_, reflected, compare_to):
    """Keep pg_trgm's own objects out of autogenerate."""
    if type_ == "table" and name in {"pg_stat_statements"}:
        return False
    return True


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        include_object=include_object,
        compare_type=False,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            include_object=include_object,
            # Explicit, not assumed: Alembic defaults compare_type to True,
            # which makes autogenerate propose noisy changes to the
            # lang_code DOMAIN on every run.
            compare_type=False,
            # Constraint names must match the metadata convention, or
            # downgrade cannot drop what upgrade created.
            include_schemas=False,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
