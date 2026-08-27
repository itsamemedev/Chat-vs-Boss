"""Tests fuer Balancing-Formeln."""

from __future__ import annotations

from game.balance import BalanceConfig
from game.defaults import settings_rows
from game.players import xp_to_next


def test_xp_curve_monotonic_and_formula():
    b = BalanceConfig()
    assert xp_to_next(1, b) == round(60 * 1 ** 1.5)   # 60
    assert xp_to_next(10, b) == round(60 * 10 ** 1.5)  # 1897
    # streng monoton steigend
    values = [xp_to_next(lvl, b) for lvl in range(1, 30)]
    assert all(values[i] < values[i + 1] for i in range(len(values) - 1))


def test_combo_multiplier_thresholds():
    b = BalanceConfig()
    assert b.combo_multiplier(0) == 1.0
    assert b.combo_multiplier(4) == 1.0
    assert b.combo_multiplier(5) == 1.15
    assert b.combo_multiplier(24) == 1.3
    assert b.combo_multiplier(25) == 1.6
    assert b.combo_multiplier(1000) == 2.5


def test_phase_for_remaining():
    b = BalanceConfig()
    assert b.phase_for_remaining(300) == "spawn"
    assert b.phase_for_remaining(200) == "aggression"  # special erst ab <=180
    assert b.phase_for_remaining(170) == "special"
    assert b.phase_for_remaining(90) == "enrage"       # last_stand erst ab <=60
    assert b.phase_for_remaining(50) == "last_stand"
    assert b.phase_for_remaining(10) == "frenzy"


def test_settings_derive_from_balance():
    # settings_rows() darf nicht von der BalanceConfig abweichen (eine Quelle).
    b = BalanceConfig()
    rows = {r["key"]: r["value"] for r in settings_rows(b)}
    assert rows["round.duration_sec"] == b.round_duration_sec
    assert rows["xp.curve_factor"] == b.xp_curve_factor
    assert rows["boss.target_clear_sec"] == b.boss_target_clear_sec
