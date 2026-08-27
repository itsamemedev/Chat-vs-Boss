"""Tests fuer die Balancing-Simulation."""

from __future__ import annotations

from game.simulation import SimConfig, run_simulation


async def test_simulation_runs_and_returns_result():
    cfg = SimConfig(rounds=3, n_viewers=20, active_chatters=6,
                    chat_rate_per_active_per_min=12, gift_rate_per_min=6, dt=3.0)
    result = await run_simulation(cfg)
    assert result.rounds == 3
    assert 0.0 <= result.win_rate <= 1.0
    assert sum(result.class_distribution.values()) == 20
    assert result.level_avg >= 1.0


async def test_simulation_is_deterministic():
    cfg = SimConfig(rounds=5, n_viewers=30, dt=3.0, seed=99)
    a = await run_simulation(cfg)
    b = await run_simulation(cfg)
    assert a.wins == b.wins
    assert a.level_max == b.level_max
    assert a.class_distribution == b.class_distribution


async def test_activity_affects_outcome():
    # Toter Chat sollte nicht besser abschneiden als sehr aktiver Chat.
    dead = SimConfig(rounds=30, n_viewers=80, active_chatters=2,
                     chat_rate_per_active_per_min=3, gift_rate_per_min=0, dt=2.0)
    active = SimConfig(rounds=30, n_viewers=80, active_chatters=40,
                       chat_rate_per_active_per_min=20, gift_rate_per_min=20, dt=2.0)
    r_dead = await run_simulation(dead)
    r_active = await run_simulation(active)
    assert r_active.win_rate >= r_dead.win_rate
