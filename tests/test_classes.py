"""Tests fuer Klassen, Stat-Ableitung und Skill-Freischaltung."""

from __future__ import annotations

from game.classes import derive_stats, load_class_defs
from game.skills import newly_unlocked, unlocked_slots


def test_six_classes_loaded():
    defs = load_class_defs()
    assert set(defs) == {"warrior", "mage", "hunter", "paladin", "assassin", "support"}


def test_derive_stats_base_plus_growth():
    defs = load_class_defs()
    warrior = defs["warrior"]
    lvl1 = derive_stats(warrior, 1)
    assert lvl1.hp_max == 120          # base
    assert lvl1.atk == 14
    lvl5 = derive_stats(warrior, 5)
    assert lvl5.hp_max == 120 + 18 * 4  # base + growth*(L-1) = 192
    assert lvl5.atk == 14 + 3 * 4       # 26


def test_crit_dmg_from_base():
    defs = load_class_defs()
    assassin = derive_stats(defs["assassin"], 10)
    assert assassin.crit_chance == 0.30   # keine Crit-Growth definiert
    assert assassin.crit_dmg == 2.0


def test_skill_unlocks():
    assert unlocked_slots(1) == ["basic_attack"]
    assert "ultimate" in unlocked_slots(12)
    assert newly_unlocked(2, 3) == ["skill_1"]
    assert newly_unlocked(11, 12) == ["ultimate"]
    assert newly_unlocked(5, 5) == []
