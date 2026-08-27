"""Tests fuer die ORM-Modelle."""

from __future__ import annotations

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import (
    Boss,
    BossInstance,
    CharacterClass,
    Gift,
    Player,
    PlayerProgression,
    PlayerStats,
    Round,
    StatusEffect,
)


def _make_class(session, class_id="warrior"):
    cc = CharacterClass(id=class_id, name="Krieger", role="bruiser",
                        base_stats={"hp": 120}, growth={"hp": 18})
    session.add(cc)
    session.flush()
    return cc


def test_create_player_with_class(session):
    _make_class(session)
    p = Player(tiktok_user_id="7100000000000000000", unique_id="kevin",
               nickname="Kevin", class_id="warrior")
    session.add(p)
    session.commit()

    loaded = session.query(Player).filter_by(unique_id="kevin").one()
    assert loaded.level == 1
    assert loaded.xp == 0
    assert loaded.character_class.name == "Krieger"


def test_tiktok_user_id_unique(session):
    _make_class(session)
    session.add(Player(tiktok_user_id="123", unique_id="a", class_id="warrior"))
    session.commit()
    session.add(Player(tiktok_user_id="123", unique_id="b", class_id="warrior"))
    with pytest.raises(IntegrityError):
        session.commit()


def test_one_to_one_stats_and_progression(session):
    _make_class(session)
    p = Player(tiktok_user_id="1", unique_id="a", class_id="warrior")
    p.stats = PlayerStats(hp_max=120, atk=14, defense=12, spd=8)
    p.progression = PlayerProgression(total_damage=500, wins=1)
    session.add(p)
    session.commit()

    loaded = session.query(Player).filter_by(unique_id="a").one()
    assert loaded.stats.hp_max == 120
    assert loaded.stats.defense == 12
    assert loaded.progression.total_damage == 500


def test_cascade_delete_player(session):
    _make_class(session)
    p = Player(tiktok_user_id="1", unique_id="a", class_id="warrior")
    p.stats = PlayerStats(hp_max=100)
    p.progression = PlayerProgression()
    session.add(p)
    session.commit()

    session.delete(p)
    session.commit()

    assert session.query(PlayerStats).count() == 0
    assert session.query(PlayerProgression).count() == 0


def test_json_roundtrip(session):
    effect = StatusEffect(
        id="burn", name="Burn", kind="debuff",
        modifiers={"atk": -0.1}, dot={"element": "fire", "per_tick": 12},
        stacking_policy="stack_intensity", max_stacks=5, duration=6.0, tick_interval=1.0)
    session.add(effect)
    session.commit()

    loaded = session.query(StatusEffect).filter_by(id="burn").one()
    assert loaded.dot["element"] == "fire"
    assert loaded.modifiers["atk"] == -0.1
    assert loaded.max_stacks == 5


def test_gift_config(session):
    session.add(Gift(tiktok_gift_id=5655, name="Rose", coin_value=1,
                     category="basic", action_type="energy", energy=5))
    session.commit()
    loaded = session.query(Gift).filter_by(tiktok_gift_id=5655).one()
    assert loaded.name == "Rose"
    assert loaded.multiplier == 1.0  # default


def test_round_with_multiple_boss_instances(session):
    boss = Boss(id="warden", name="Ashen Warden", tier=2, base_stats={"hp": 5000})
    session.add(boss)
    rnd = Round()
    rnd.boss_instances.append(
        BossInstance(boss_id="warden", level=1, hp_max=5000, hp_current=5000))
    rnd.boss_instances.append(  # Eskalation: zweiter Boss in derselben Runde
        BossInstance(boss_id="warden", level=2, hp_max=8000, hp_current=8000, phase="escalation"))
    session.add(rnd)
    session.commit()

    loaded = session.query(Round).one()
    assert len(loaded.boss_instances) == 2


def test_foreign_key_enforced(session):
    # SQLite-FKs sind via PRAGMA aktiv -> ungueltige class_id muss scheitern.
    session.add(Player(tiktok_user_id="1", unique_id="a", class_id="does_not_exist"))
    with pytest.raises(IntegrityError):
        session.commit()
