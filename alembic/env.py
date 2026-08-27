"""Alembic-Umgebung — an app.config und app.models angebunden.

URL-Reihenfolge:  -x db_url=...  >  app.config.Config (liest .env)
Batch-Modus ist aktiv (render_as_batch=True) -> SQLite kann spaetere ALTERs
ausfuehren; auf MariaDB unschaedlich.
"""

from __future__ import annotations

from logging.config import fileConfig

from alembic import context

from app.config import Config
from app.database import Base, make_engine

# Modelle importieren -> registriert alle Tabellen an Base.metadata.
import app.models  # noqa: F401,E402

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def get_url() -> str:
    x_args = context.get_x_argument(as_dictionary=True)
    if "db_url" in x_args:
        return x_args["db_url"]
    return Config.load().database_url


def run_migrations_offline() -> None:
    context.configure(
        url=get_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = make_engine(get_url())
    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=True,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
