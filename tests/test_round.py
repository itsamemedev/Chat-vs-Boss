"""Tests fuer Combo-Zustand und Runden-Multiplikatoren."""

from __future__ import annotations

from game.balance import BalanceConfig
from game.boss import make_boss
from game.round import ComboState, RuntimeRound


def test_combo_registers_and_grows():
    c = ComboState()
    c.register(now=0.0, window=4.0)
    c.register(now=1.0, window=4.0)
    c.register(now=2.0, window=4.0)
    assert c.count == 3


def test_combo_resets_after_window():
    c = ComboState()
    c.register(now=0.0, window=4.0)
    c.register(now=10.0, window=4.0)  # Luecke > Fenster -> reset, dann +1
    assert c.count == 1


def test_combo_decay():
    c = ComboState()
    c.register(now=0.0, window=4.0)
    c.decay_if_expired(now=10.0, window=4.0)
    assert c.count == 0


def test_combo_multiplier_from_balance():
    b = BalanceConfig()
    assert b.combo_multiplier(0) == 1.0
    assert b.combo_multiplier(5) == 1.15
    assert b.combo_multiplier(100) == 2.5
    assert b.combo_multiplier(1000) == 2.5  # Cap


def test_round_multipliers_default_one():
    b = BalanceConfig()
    boss = make_boss(b, team_base_dps=1000.0)
    rnd = RuntimeRound(round_id=1, balance=b, boss=boss,
                       fortress_hp_max=1000, fortress_hp=1000, duration=300)
    assert rnd.team_damage_multiplier() == 1.0
    assert rnd.fortress_damage_multiplier() == 1.0
    assert rnd.combo_multiplier() == 1.0


def test_phase_for_remaining():
    b = BalanceConfig()
    assert b.phase_for_remaining(300) == "spawn"
    assert b.phase_for_remaining(110) == "enrage"
    assert b.phase_for_remaining(20) == "frenzy"
