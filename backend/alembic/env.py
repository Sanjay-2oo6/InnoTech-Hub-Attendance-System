from logging.config import fileConfig
import atexit
import faulthandler
import sys as _sys

# Deployment diagnostics: on Railway the container exited silently right after
# Alembic connected. faulthandler prints a traceback even on a hard crash, and
# the atexit hook shows whether Alembic itself finished cleanly.
faulthandler.enable()
atexit.register(lambda: print("[alembic] process exiting normally", file=_sys.stderr, flush=True))

from sqlalchemy import engine_from_config
from sqlalchemy import pool

from alembic import context

# Import settings
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app.core.config import settings
from app.models import Base

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Override sqlalchemy.url with the one from settings
# Convert async URL to sync URL for Alembic
database_url = settings.DATABASE_URL

if database_url.startswith("postgresql+asyncpg://"):
    # Use psycopg (v3) for Alembic migrations
    database_url = database_url.replace(
        "postgresql+asyncpg://",
        "postgresql+psycopg://",
        1,
    )
elif database_url.startswith("postgresql://"):
    # Use psycopg (v3) for Alembic migrations
    database_url = database_url.replace(
        "postgresql://",
        "postgresql+psycopg://",
        1,
    )

config.set_main_option("sqlalchemy.url", database_url)

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# add your model's MetaData object here
# for 'autogenerate' support
# from myapp import mymodel
# target_metadata = mymodel.Base.metadata
target_metadata = Base.metadata

# other values from the config, defined by the needs of env.py,
# can be acquired:
# my_important_option = config.get_main_option("my_important_option")
# ... etc.


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode.

    In this scenario we need to create an Engine
    and associate a connection with the context.

    """
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        # Some revision ids (e.g. "20260908_1200_create_backup_metadata") are
        # longer than Alembic's default varchar(32) version column, so a fresh
        # database fails partway through. Widen it up front; no-op if wide already.
        if connection.dialect.name == "postgresql":
            from sqlalchemy import text

            connection.execute(text(
                "CREATE TABLE IF NOT EXISTS alembic_version ("
                "version_num VARCHAR(255) NOT NULL, "
                "CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num))"
            ))
            connection.execute(text(
                "ALTER TABLE alembic_version ALTER COLUMN version_num TYPE VARCHAR(255)"
            ))
            connection.commit()

        context.configure(
            connection=connection, target_metadata=target_metadata
        )

        from alembic.runtime.migration import MigrationContext
        before = MigrationContext.configure(connection).get_current_revision()
        print(f"[alembic] connected; current revision: {before}", file=_sys.stderr, flush=True)

        with context.begin_transaction():
            context.run_migrations()

        after = MigrationContext.configure(connection).get_current_revision()
        print(f"[alembic] migrations finished; revision now: {after}", file=_sys.stderr, flush=True)


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
