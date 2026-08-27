"""Tests fuer Combat-Mathe und Stat-Ableitung."""

from __future__ import annotations

from game.classes import derive_stats, load_class_defs
from game.combat import expected_hit, mitigation, player_dps


def test_mitigation_bounds():
    assert mitigation(0) == 1.0
    assert mitigation(100, 100) == 0.5
    assert 0.0 < mitigation(50) < 1.0
    assert mitigation(-10) == 1.0  # negative defense -> voller Schaden


def test_expected_hit_without_crit():
    assert expected_hit(100, 0.0, 2.0) == 100


def test_expected_hit_with_crit():
    # 50% Crit @ 2x -> Erwartungswert 1.5x
    assert expected_hit(100, 0.5, 2.0) == 150


def test_player_dps_scales_with_coef():
    a = player_dps(20, 0.1, 1.5, 0.5)
    b = player_dps(20, 0.1, 1.5, 1.0)
    assert b == 2 * a


def test_derive_stats_level_scaling():
    classes = load_class_defs()
    warrior = classes["warrior"]
    s1 = derive_stats(warrior, 1)
    s5 = derive_stats(warrior, 5)
    assert s1.hp_max == warrior.base_stats["hp"]
    assert s5.hp_max == warrior.base_stats["hp"] + warrior.growth["hp"] * 4
    assert s5.atk > s1.atk
