"""Tests fuer die GameEngine (Orchestrierung, ueber den Event-Bus)."""

from __future__ import annotations

from app.eventbus import EventBus
from app.events import ChatMessageEvent, PlayerJoinedEvent
from game.balance import BalanceConfig
from game.engine import GameEngine


def make_engine():
    return GameEngine(EventBus(), BalanceConfig())


async def _register(engine, n=5):
    for i in range(n):
        await engine.bus.publish(PlayerJoinedEvent(user_id=f"u{i}", username=f"n{i}"))


async def test_join_via_bus_registers():
    engine = make_engine()
    await _register(engine, 3)
    assert len(engine.registry.players) == 3


async def test_start_round_initializes_state():
    engine = make_engine()
    await _register(engine, 5)
    rnd = engine.start_round()
    assert rnd.boss.hp_max > 0
    assert rnd.fortress_hp > 0
    assert rnd.phase == "spawn"
    assert not rnd.finished


async def test_chat_builds_combo_and_damage():
    engine = make_engine()
    await _register(engine, 3)
    engine.start_round()
    await engine.bus.publish(ChatMessageEvent(user_id="u0", username="n0", text="los"))
    player = engine.registry.players["u0"]
    assert player.round_combo_hits >= 1
    assert engine.round.combo.count >= 1
    assert player.round_damage > 0


async def test_round_reaches_a_result():
    engine = make_engine()
    await _register(engine, 8)
    engine.start_round()
    await engine.emit_round_started()
    steps = 0
    while engine.round is not None and not engine.round.finished and steps < 400:
        await engine.tick(2.0)
        steps += 1
    assert engine.round.finished
    assert engine.round.result in {"win", "loss"}


async def test_boss_defeat_escalates_when_time_remains():
    engine = make_engine()
    await _register(engine, 5)
    rnd = engine.start_round()
    old_tier = rnd.boss.tier
    rnd.boss.hp_current = 0.0  # Boss sofort besiegt, aber viel Restzeit
    await engine.tick(1.0)
    assert rnd.bosses_defeated >= 1
    # Eskalation: neuer, staerkerer Boss statt Rundenende
    assert engine.round.boss.tier == old_tier + 1
    assert not engine.round.finished


async def test_fortress_fall_without_kill_is_loss():
    engine = make_engine()
    await _register(engine, 5)
    rnd = engine.start_round()
    rnd.fortress_hp = 0.0
    rnd.boss.hp_current = rnd.boss.hp_max  # kein Boss besiegt
    summary = await engine.tick(1.0)
    assert summary is not None
    assert summary.result == "loss"


async def test_levelup_event_emitted():
    engine = make_engine()
    got: list[int] = []
    from app.events import PlayerLevelUpEvent
    engine.bus.subscribe(PlayerLevelUpEvent, lambda e: got.append(e.new_level))
    await _register(engine, 1)
    player = engine.registry.players["u0"]
    await engine._award(player, 100_000)  # viel XP -> mehrere Level-Ups
    assert got and max(got) > 1
