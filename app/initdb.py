"""Kleines DB-CLI.

    python -m app.initdb            # Migration -> head + Seed-Daten
    python -m app.initdb --seed-only

Fuer Prod: `alembic upgrade head` fuer Migrationen, dann dieses Tool mit
--seed-only, oder direkt beim ersten Deploy ohne Flag.
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from alembic import command
from alembic.config import Config as AlembicConfig

from app.config import Config
from app.database import make_engine, make_session_factory, session_scope
from app.logging_config import kv, setup_logging
from app.seed import seed_defaults

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _alembic_config(db_url: str) -> AlembicConfig:
    cfg = AlembicConfig(str(PROJECT_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
    cfg.cmd_opts = type("Opts", (), {"x": [f"db_url={db_url}"]})()
    return cfg


def main() -> None:
    parser = argparse.ArgumentParser(description="DB initialisieren")
    parser.add_argument("--seed-only", action="store_true",
                        help="nur Seed-Daten, keine Migration")
    args = parser.parse_args()

    config = Config.load()
    setup_logging(config)
    log = logging.getLogger("initdb")

    if not args.seed_only:
        log.info("migrate %s", kv(url=config.database_url))
        command.upgrade(_alembic_config(config.database_url), "head")

    engine = make_engine(config.database_url)
    factory = make_session_factory(engine)
    with session_scope(factory) as session:
        seed_defaults(session)
    engine.dispose()
    log.info("seed_done %s", kv(status="ok"))


if __name__ == "__main__":
    main()
