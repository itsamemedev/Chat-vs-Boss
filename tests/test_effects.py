"""Tests fuer das Status-Effekt-System."""

from __future__ import annotations

from game.effects import EffectContainer, EffectDef


def _dot(policy="none", max_stacks=1, per_tick=10.0, duration=5.0):
    return EffectDef("d", "D", "debuff", dot_per_tick=per_tick,
                     stacking_policy=policy, max_stacks=max_stacks,
                     duration=duration, tick_interval=1.0)


def test_apply_and_contains():
    c = EffectContainer()
    c.apply(_dot())
    assert "d" in c
    assert len(c) == 1


def test_policy_none_ignores_reapply():
    c = EffectContainer()
    c.apply(_dot(policy="none", duration=5.0))
    c.tick(2.0)  # remaining 3
    c.apply(_dot(policy="none", duration=5.0))  # ignoriert
    # Restdauer unveraendert -> nach weiteren 3s abgelaufen
    c.tick(3.0)
    assert "d" not in c


def test_policy_refresh():
    c = EffectContainer()
    c.apply(_dot(policy="refresh", duration=5.0))
    c.tick(4.0)
    c.apply(_dot(policy="refresh", duration=5.0))  # remaining zurueck auf 5
    c.tick(4.0)
    assert "d" in c


def test_policy_stack_intensity():
    c = EffectContainer()
    c.apply(_dot(policy="stack_intensity", max_stacks=3))
    c.apply(_dot(policy="stack_intensity", max_stacks=3))
    assert c.stacks_of("d") == 2
    c.apply(_dot(policy="stack_intensity", max_stacks=3))
    c.apply(_dot(policy="stack_intensity", max_stacks=3))  # Cap
    assert c.stacks_of("d") == 3


def test_policy_stack_duration():
    c = EffectContainer()
    c.apply(_dot(policy="stack_duration", duration=5.0))
    c.tick(3.0)  # remaining 2
    c.apply(_dot(policy="stack_duration", duration=5.0))  # remaining 2+5=7
    c.tick(6.0)
    assert "d" in c


def test_dot_damage_accumulates():
    c = EffectContainer()
    c.apply(_dot(per_tick=10.0, duration=5.0))
    total = c.tick(3.0)  # 3 Ticks a 10
    assert total == 30.0


def test_dot_scales_with_stacks():
    c = EffectContainer()
    c.apply(_dot(policy="stack_intensity", max_stacks=5, per_tick=10.0, duration=5.0))
    c.apply(_dot(policy="stack_intensity", max_stacks=5, per_tick=10.0, duration=5.0))
    total = c.tick(1.0)  # 1 Tick, 2 Stacks
    assert total == 20.0


def test_expiry_removes_effect():
    c = EffectContainer()
    c.apply(_dot(duration=2.0))
    c.tick(2.5)
    assert "d" not in c


def test_stat_multiplier_and_additive():
    c = EffectContainer()
    c.apply(EffectDef("ab", "ArmorBreak", "debuff",
                      modifiers={"defense": -0.2}, stacking_policy="stack_intensity",
                      max_stacks=3, duration=10.0))
    c.apply(EffectDef("ab", "ArmorBreak", "debuff",
                      modifiers={"defense": -0.2}, stacking_policy="stack_intensity",
                      max_stacks=3, duration=10.0))
    assert abs(c.stat_multiplier("defense") - 0.6) < 1e-9  # 1 - 0.2*2
    c2 = EffectContainer()
    c2.apply(EffectDef("v", "Vuln", "debuff", modifiers={"damage_taken": 0.3},
                       duration=5.0))
    assert abs(c2.additive("damage_taken") - 0.3) < 1e-9


def test_regeneration_is_negative_dot():
    c = EffectContainer()
    c.apply(EffectDef("regen", "Regen", "buff", dot_per_tick=-20.0, duration=5.0))
    total = c.tick(1.0)
    assert total == -20.0  # negativ = Heilung
