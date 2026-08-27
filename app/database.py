"""Datenbank-Fundament: Engine, Base, Session-Factory.

Cross-DB-Design (SQLite fuer Dev, MariaDB fuer Prod):

* Eine feste `naming_convention` auf der Metadata -> stabile, benannte
  Constraints. Wichtig fuer Alembic + SQLite (Batch-ALTER braucht Namen).
* SQLite: Foreign Keys werden per PRAGMA pro Verbindung eingeschaltet
  (sonst ignoriert SQLite sie stillschweigend).
* Alle Zeitstempel sind **naive UTC** (portabel ueber SQLite/MariaDB) -> `utcnow()`.
* `init_db()` (create_all) nur fuer Tests/Dev; Prod migriert ueber Alembic.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone

from sqlalchemy import MetaData, create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def utcnow() -> datetime:
    """Naive UTC-Zeit — konsistent und portabel ueber SQLite/MariaDB."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def make_engine(database_url: str, echo: bool = False) -> Engine:
    connect_args: dict = {}
    is_sqlite = database_url.startswith("sqlite")
    if is_sqlite:
        connect_args = {"check_same_thread": False}

    engine = create_engine(
        database_url,
        echo=echo,
        future=True,
        pool_pre_ping=True,
        connect_args=connect_args,
    )

    if is_sqlite:
        @event.listens_for(engine, "connect")
        def _enable_sqlite_fk(dbapi_conn, _record):  # noqa: ANN001
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False, future=True)


@contextmanager
def session_scope(factory: sessionmaker[Session]) -> Iterator[Session]:
    """Transaktions-Kontext: commit bei Erfolg, rollback bei Exception."""
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def init_db(engine: Engine) -> None:
    """Erzeugt alle Tabellen (nur Tests/Dev — Prod nutzt Alembic)."""
    # Import mit Nebeneffekt: registriert alle Modelle an Base.metadata.
    from app import models  # noqa: F401

    Base.metadata.create_all(engine)
