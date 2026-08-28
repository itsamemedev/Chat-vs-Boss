"""GameEngine — Orchestrierung.

Zeitmodell: fester Timestep. `tick(dt)` treibt die Runde voran (simulierte
Sekunden). In Tests/Simulation wird tick in einer Schleife gerufen -> 1000 Runden
laufen ohne Echtzeit-Warten. In Produktion ruft ein Treiber tick(real_dt) ~20x/s.

Combat pro Tick (Ueberblick):
* Passiv-DPS der anwesenden "Armee" -> Boss (nach Mitigation, Combo, Team-Buffs)
* Boss-DoT-Debuffs / Regeneration -> Boss-HP (echter Schaden/Heilung)
* Boss -> Festung (nach Phase, Frenzy, Team-Shield)
* Combo-Decay, Phasenwechsel, periodische Boss-KI
Ende: Festung faellt (loss) | Boss besiegt (win, ggf. Eskalation) | Timer (win, wenn
mind. 1 Boss besiegt, sonst loss). Danach XP-Verteilung + MVP.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field

from app.eventbus import EventBus
from app.events import (
    BossDefeatedEvent,
    BossPhaseChangedEvent,
    ChatMessageEvent,
    GiftReceivedEvent,
    PlayerJoinedEvent,
    PlayerLevelUpEvent,
    RoundEndedEvent,
    RoundStartedEvent,
)
from app.logging_config import kv
from game.balance import BalanceConfig
from game.boss import BossAI, RuntimeBoss, make_boss
from game.combat import mitigation, player_dps
from game.effects import DEFAULT_EFFECTS
from game.gifts import GiftCatalog
from game.players import PlayerRegistry, RuntimePlayer
from game.round import RuntimeRound

_CHAT_BURST_COEF = 2.5     # Chat-Interaktion -> Sofortschaden (in "Treffern")
_AI_DECISION_INTERVAL = 5.0
_MAX_TIER = 4


@dataclass
class RoundSummary:
    round_id: int
    result: str
    duration: float
    bosses_defeated: int
    boss_hp_max: float
    mvp: str | None
    top_damage: list[tuple[str, float]] = field(default_factory=list)
    active_players: int = 0


class GameEngine:
    def __init__(self, bus: EventBus, balance: BalanceConfig | None = None,
                 registry: PlayerRegistry | None = None,
                 catalog: "GiftCatalog | None" = None,
                 logger: logging.Logger | None = None):
        self.bus = bus
        self.balance = balance or BalanceConfig()
        self.registry = registry or PlayerRegistry(self.balance)
        self.ai = BossAI(self.balance)
        self.catalog = catalog or GiftCatalog(self.balance)
        self.log = logger or logging.getLogger("engine")

        self.now: float = 0.0
        self.round: RuntimeRound | None = None
        self._round_counter = 0
        self._last_ai_decision = 0.0
        self._last_team_dps = 0.0

        bus.subscribe(ChatMessageEvent, self.on_chat)
        bus.subscribe(GiftReceivedEvent, self.on_gift)
        bus.subscribe(PlayerJoinedEvent, self.on_join)

    # === Event-Handler ========================================================

    async def on_join(self, event: PlayerJoinedEvent) -> None:
        self.registry.get_or_create(event.user_id, event.username)

    async def on_chat(self, event: ChatMessageEvent) -> None:
        player, _ = self.registry.get_or_create(event.user_id, event.username)
        xp = self.registry.award_chat_xp(player, self.now, event.text)
        if xp:
            await self._award(player, xp)
        if self.round and not self.round.finished:
            burst = self._expected_hit(player) * _CHAT_BURST_COEF
            self._apply_player_burst(player, burst)
            self._register_combo(player)

    async def on_gift(self, event: GiftReceivedEvent) -> None:
        # DB-getriebene Gift->Aktion-Zuordnung via GiftCatalog. Wert -> Aktion,
        # Schaden gedaempft (base * value^exp, gedeckelt). Rose/Kleinst -> Energie
        # + Combo; grosse Gifts -> Team-Buff; sehr grosse -> Ultimate.
        player, _ = self.registry.get_or_create(event.user_id, event.username)
        resolved = self.catalog.resolve(event.gift_id, event.coin_value,
                                        event.repeat_count)
        player.stats.energy += resolved.energy
        if resolved.xp:
            await self._award(player, resolved.xp)

        rnd = self.round
        if rnd is None or rnd.finished:
            return

        if resolved.damage > 0:
            self._apply_player_burst(player, resolved.damage)
        if resolved.debuff_id and resolved.debuff_id in DEFAULT_EFFECTS:
            rnd.boss.effects.apply(DEFAULT_EFFECTS[resolved.debuff_id])
            player.round_debuff += resolved.damage or 1.0
        if resolved.team_buff_id and resolved.team_buff_id in DEFAULT_EFFECTS:
            rnd.team_effects.apply(DEFAULT_EFFECTS[resolved.team_buff_id])
            player.round_support += 1.0
        self._register_combo(player)

    def _register_combo(self, player: RuntimePlayer) -> None:
        """Combo hochzaehlen und ggf. einen Team-Buff bei Meilenstein ausloesen."""
        rnd = self.round
        if rnd is None:
            return
        rnd.combo.register(self.now, self.balance.combo_window_sec)
        player.round_combo_hits += 1
        buff_id = self.balance.combo_teambuff_id
        if (rnd.combo.count >= self.balance.combo_teambuff_at
                and buff_id not in rnd.team_effects
                and buff_id in DEFAULT_EFFECTS):
            rnd.team_effects.apply(DEFAULT_EFFECTS[buff_id])

    # === Rundensteuerung ======================================================

    def _team_base_dps(self) -> float:
        return sum(
            player_dps(p.stats.atk, p.stats.crit_chance, p.stats.crit_dmg,
                       self.balance.dps_coef)
            for p in self.registry.present_players())

    def start_round(self) -> RuntimeRound:
        for p in self.registry.present_players():
            p.reset_round()
        team_dps = self._team_base_dps()
        active_count = len(self.registry.present_players())
        boss = make_boss(self.balance, team_dps, tier=2)
        fortress = (self.balance.fortress_hp_base
                    + self.balance.fortress_hp_per_player * active_count)
        self._round_counter += 1
        self.round = RuntimeRound(
            round_id=self._round_counter, balance=self.balance, boss=boss,
            fortress_hp_max=fortress, fortress_hp=fortress,
            duration=self.balance.round_duration_sec, phase="spawn")
        self._last_ai_decision = self.now
        self.log.info("round_start %s", kv(round=self.round.round_id,
                      boss_hp=round(boss.hp_max), fortress=round(fortress),
                      players=active_count))
        return self.round

    async def emit_round_started(self) -> None:
        assert self.round is not None
        await self.bus.publish(RoundStartedEvent(
            round_id=self.round.round_id, boss_name=self.round.boss.name))

    async def tick(self, dt: float) -> RoundSummary | None:
        self.now += dt
        rnd = self.round
        if rnd is None or rnd.finished:
            return None

        rnd.elapsed += dt
        await self._update_phase(rnd)
        self._maybe_ai(rnd)
        self._resolve_combat(rnd, dt)
        rnd.combo.decay_if_expired(self.now, self.balance.combo_window_sec)

        summary = await self._check_end(rnd)
        return summary

    # === interne Kampf-/Zustandslogik =========================================

    async def _update_phase(self, rnd: RuntimeRound) -> None:
        new_phase = self.balance.phase_for_remaining(rnd.remaining)
        if new_phase != rnd.phase:
            rnd.phase = new_phase
            await self.bus.publish(BossPhaseChangedEvent(
                round_id=rnd.round_id, phase=new_phase))

    def _maybe_ai(self, rnd: RuntimeRound) -> None:
        if self.now - self._last_ai_decision >= _AI_DECISION_INTERVAL:
            self._last_ai_decision = self.now
            self.ai.decide(rnd.boss, self._last_team_dps, rnd.phase)

    def _resolve_combat(self, rnd: RuntimeRound, dt: float) -> None:
        boss = rnd.boss
        combo = rnd.combo_multiplier()
        team_mult = rnd.team_damage_multiplier()
        mit = mitigation(boss.effective_defense(), self.balance.armor_constant)
        incoming = boss.incoming_multiplier()
        factor = dt * mit * combo * team_mult * incoming

        # Passiv-DPS der Armee -> Boss (ein Durchlauf, pro Spieler attribuiert).
        total_base_dps = 0.0
        boss_damage = 0.0
        for p in self.registry.present_players():
            dps = player_dps(p.stats.atk, p.stats.crit_chance, p.stats.crit_dmg,
                             self.balance.dps_coef)
            total_base_dps += dps
            dmg = dps * factor
            p.round_damage += dmg
            boss_damage += dmg
        self._last_team_dps = total_base_dps * combo * team_mult
        boss.take_damage(boss_damage)

        # Boss-Effekte: DoT-Debuffs (Schaden) + Regeneration (Heilung) netto.
        net = boss.effects.tick(dt)
        if net > 0:
            boss.take_damage(net)
        elif net < 0:
            boss.heal(-net)

        # Boss -> Festung.
        phase_mult = self.balance.phase_boss_dmg_mult.get(rnd.phase, 1.0)
        frenzy = self.balance.frenzy_attack_rate if rnd.phase == "frenzy" else 1.0
        fort_mit = mitigation(self.balance.fortress_defense, self.balance.armor_constant)
        fort_dmg = (boss.effective_atk() * phase_mult * frenzy * dt
                    * fort_mit * rnd.fortress_damage_multiplier())
        rnd.fortress_hp -= fort_dmg

        # Team-Buff-Effekte altern lassen; negativer DoT = Festungs-Heilung.
        team_net = rnd.team_effects.tick(dt)
        if team_net < 0:
            rnd.fortress_hp = min(rnd.fortress_hp_max, rnd.fortress_hp - team_net)

    async def _check_end(self, rnd: RuntimeRound) -> RoundSummary | None:
        boss = rnd.boss

        if rnd.fortress_hp <= 0:
            rnd.result = "win" if rnd.bosses_defeated >= 1 else "loss"
            return await self._resolve(rnd)

        if not boss.alive:
            rnd.bosses_defeated += 1
            await self.bus.publish(BossDefeatedEvent(
                round_id=rnd.round_id, boss_name=boss.name))
            if (rnd.remaining >= self.balance.escalation_min_remaining_sec
                    and boss.tier < _MAX_TIER):
                rnd.boss = make_boss(self.balance, self._team_base_dps(),
                                     tier=boss.tier + 1)
                await self.bus.publish(BossPhaseChangedEvent(
                    round_id=rnd.round_id, phase="escalation"))
                return None
            rnd.result = "win"
            return await self._resolve(rnd)

        if rnd.elapsed >= rnd.duration:
            rnd.result = "win" if rnd.bosses_defeated >= 1 else "loss"
            return await self._resolve(rnd)

        return None

    async def _resolve(self, rnd: RuntimeRound) -> RoundSummary:
        present = self.registry.present_players()
        win = rnd.result == "win"

        mvp = max(present, key=lambda p: p.round_damage, default=None)
        xp_mult = 1.0 + rnd.team_effects.additive("xp_mult")  # Gold Rush
        for p in present:
            xp = self.balance.xp_round_played
            if win:
                xp += self.balance.xp_win
            xp += round(self.balance.xp_per_damage_coef * math.log10(1 + p.round_damage))
            await self._award(p, round(xp * xp_mult))
        if mvp is not None:
            await self._award(mvp, self.balance.xp_mvp)

        top = sorted(present, key=lambda p: p.round_damage, reverse=True)[:3]
        summary = RoundSummary(
            round_id=rnd.round_id, result=rnd.result or "loss",
            duration=round(rnd.elapsed, 1), bosses_defeated=rnd.bosses_defeated,
            boss_hp_max=round(rnd.boss.hp_max), mvp=mvp.username if mvp else None,
            top_damage=[(p.username, round(p.round_damage)) for p in top],
            active_players=len(present))
        await self.bus.publish(RoundEndedEvent(
            round_id=rnd.round_id, result=summary.result,
            mvp_username=summary.mvp))
        self.log.info("round_end %s", kv(round=rnd.round_id, result=summary.result,
                      bosses=rnd.bosses_defeated, mvp=summary.mvp,
                      players=summary.active_players))
        return summary

    async def force_end(self, result: str = "loss") -> "RoundSummary | None":
        """God-Mode: laufende Runde sofort mit gegebenem Ergebnis beenden."""
        rnd = self.round
        if rnd is None or rnd.finished:
            return None
        rnd.result = result if result in ("win", "loss") else "loss"
        return await self._resolve(rnd)

    # === Hilfen ===============================================================

    def _expected_hit(self, player: RuntimePlayer) -> float:
        from game.combat import expected_hit
        return expected_hit(player.stats.atk, player.stats.crit_chance,
                            player.stats.crit_dmg)

    def _apply_player_burst(self, player: RuntimePlayer, raw: float) -> None:
        rnd = self.round
        assert rnd is not None
        mit = mitigation(rnd.boss.effective_defense(), self.balance.armor_constant)
        dmg = (raw * mit * rnd.combo_multiplier() * rnd.team_damage_multiplier()
               * rnd.boss.incoming_multiplier())
        dealt = rnd.boss.take_damage(dmg)
        player.round_damage += dealt

    async def _award(self, player: RuntimePlayer, xp: int) -> None:
        for lvl in self.registry.add_xp(player, xp):
            await self.bus.publish(PlayerLevelUpEvent(
                user_id=player.user_id, username=player.username,
                new_level=lvl.new_level))
