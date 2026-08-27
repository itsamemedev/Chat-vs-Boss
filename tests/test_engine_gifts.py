"""Tests fuer Gift-/Team-Buff-/Combo-Integration in der Engine."""

from __future__ import annotations

from app.eventbus import EventBus
from app.events import ChatMessageEvent, GiftReceivedEvent, PlayerJoinedEvent
from game.balance import BalanceConfig
from game.effects import DEFAULT_EFFECTS
from game.engine import GameEngine


def make_engine():
    return GameEngine(EventBus(), BalanceConfig())


async def _register(engine, n=3):
    for i in range(n):
        await engine.bus.publish(PlayerJoinedEvent(user_id=f"u{i}", username=f"n{i}"))


async def test_gift_attack_damages_boss_and_builds_combo():
    engine = make_engine()
    await _register(engine)
    rnd = engine.start_round()
    hp_before = rnd.boss.hp_current
    await engine.bus.publish(GiftReceivedEvent(
        user_id="u0", username="n0", gift_id=1, gift_name="G", coin_value=8))
    assert rnd.boss.hp_current < hp_before
    assert rnd.combo.count >= 1
    assert engine.registry.players["u0"].round_damage > 0


async def test_gift_debuff_applied_to_boss():
    engine = make_engine()
    await _register(engine)
    rnd = engine.start_round()
    await engine.bus.publish(GiftReceivedEvent(
        user_id="u0", username="n0", gift_id=1, gift_name="G", coin_value=30))
    assert "vulnerability" in rnd.boss.effects
    assert rnd.boss.incoming_multiplier() > 1.0  # erhaelt mehr Schaden


async def test_gift_team_buff_amplifies_damage():
    engine = make_engine()
    await _register(engine)
    rnd = engine.start_round()
    assert rnd.team_damage_multiplier() == 1.0
    await engine.bus.publish(GiftReceivedEvent(
        user_id="u0", username="n0", gift_id=1, gift_name="G", coin_value=300))
    assert "team_berserker" in rnd.team_effects
    assert rnd.team_damage_multiplier() > 1.0


async def test_combo_milestone_triggers_team_buff():
    engine = make_engine()
    await _register(engine, 5)
    rnd = engine.start_round()
    buff_id = engine.balance.combo_teambuff_id
    # Genug schnelle Interaktionen -> Combo-Schwelle erreicht
    for i in range(engine.balance.combo_teambuff_at + 2):
        await engine.bus.publish(ChatMessageEvent(
            user_id=f"u{i % 5}", username="x", text=f"hit{i}"))
    assert rnd.combo.count >= engine.balance.combo_teambuff_at
    assert buff_id in rnd.team_effects


async def test_team_healing_heals_fortress():
    engine = make_engine()
    await _register(engine)
    rnd = engine.start_round()
    rnd.fortress_hp = rnd.fortress_hp_max * 0.5
    before = rnd.fortress_hp
    rnd.team_effects.apply(DEFAULT_EFFECTS["team_healing"])
    await engine.tick(1.0)  # ein Heil-Tick (-40)
    assert rnd.fortress_hp > before
