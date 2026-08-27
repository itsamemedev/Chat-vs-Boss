"""Tests fuer die Seed-Daten."""

from __future__ import annotations

from app.models import CharacterClass, Setting
from app.seed import seed_defaults


def test_seed_inserts_classes_and_settings(session):
    seed_defaults(session)
    session.commit()

    assert session.query(CharacterClass).count() == 6
    assert session.query(Setting).filter_by(key="round.duration_sec").one().value == 300


def test_seed_is_idempotent(session):
    seed_defaults(session)
    session.commit()
    seed_defaults(session)  # zweiter Lauf
    session.commit()

    assert session.query(CharacterClass).count() == 6
    assert session.query(Setting).count() >= 10


def test_seeded_class_has_stats(session):
    seed_defaults(session)
    session.commit()
    assassin = session.query(CharacterClass).filter_by(id="assassin").one()
    assert assassin.base_stats["crit_chance"] == 0.30
    assert assassin.signature_debuff == "poison"
