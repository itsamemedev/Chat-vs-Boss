"""Gemeinsame Fixtures: frische In-Memory-DB pro Test."""

from __future__ import annotations

import pytest

from app.database import init_db, make_engine, make_session_factory


@pytest.fixture()
def session_factory():
    # file::memory:?cache=shared waere geteilt; wir wollen pro Test isoliert.
    engine = make_engine("sqlite:///:memory:")
    init_db(engine)
    yield make_session_factory(engine)
    engine.dispose()


@pytest.fixture()
def session(session_factory):
    s = session_factory()
    yield s
    s.close()
