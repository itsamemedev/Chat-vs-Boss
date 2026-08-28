"""GameRunner — betreibt Bus + Engine fuer das Dashboard.

* Live-Modus: ein Hintergrund-Thread mit eigener asyncio-Loop tickt die Engine
  in Echtzeit; God-Mode-Aktionen werden thread-sicher auf diese Loop gescheduled.
* Test-Modus (kein Thread): Aktionen laufen synchron via asyncio.run — die Engine
  haelt keine loop-gebundenen Ressourcen, solange Autotick aus ist.

Der Runner haelt einen einfachen, unveraenderlichen Snapshot (dict), den die
SSE-Route liest, und ein Event-Log (Ring-Puffer, abonniert den Bus).
"""

from __future__ import annotations

import asyncio
import threading
from collections import deque
from dataclasses import asdict

from app.eventbus import EventBus
from app.events import (
    ChatMessageEvent,
    Event,
    GiftReceivedEvent,
    PlayerJoinedEvent,
)
from game.balance import BalanceConfig
from game.boss import make_boss
from game.effects import DEFAULT_EFFECTS
from game.engine import GameEngine


class EventLog:
    """Ring-Puffer der letzten Events (fuers Dashboard-Log)."""

    def __init__(self, bus: EventBus, capacity: int = 80) -> None:
        self._lines: deque[str] = deque(maxlen=capacity)
        bus.subscribe(Event, self._on_event)

    def _on_event(self, event: Event) -> None:
        fields = {k: v for k, v in asdict(event).items() if k != "timestamp"}
        rendered = " ".join(f"{k}={v}" for k, v in fields.items())
        self._lines.append(f"{event.name} {rendered}".strip())

    def lines(self) -> list[str]:
        return list(self._lines)


class GameRunner:
    def __init__(self, *, balance: BalanceConfig | None = None,
                 autotick: bool = False, tick_interval: float = 0.5,
                 sim_speed: float = 1.0) -> None:
        self.bus = EventBus()
        self.engine = GameEngine(self.bus, balance)
        self.log = EventLog(self.bus)
        self.autotick = autotick
        self.tick_interval = tick_interval
        self.sim_speed = sim_speed  # Spiel-Sekunden pro Echt-Sekunde
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._tick_task: asyncio.Task | None = None
        self._running = False
        self._snapshot: dict = {"active": False, "players": 0, "log": []}

    # === Lebenszyklus =========================================================

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._running = False
        loop = self._loop
        if loop is not None:
            def _shutdown() -> None:
                task = self._tick_task
                if task is not None and not task.done():
                    task.add_done_callback(lambda _: loop.stop())
                    task.cancel()
                else:
                    loop.stop()
            loop.call_soon_threadsafe(_shutdown)
        if self._thread is not None:
            self._thread.join(timeout=2.0)

    def _run_loop(self) -> None:
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        if self.autotick:
            self._tick_task = self._loop.create_task(self._tick_loop())
        try:
            self._loop.run_forever()
        finally:
            self._loop.close()

    async def _tick_loop(self) -> None:
        try:
            while self._running:
                if self.engine.round is not None and not self.engine.round.finished:
                    await self.engine.tick(self.tick_interval * self.sim_speed)
                self._rebuild_snapshot()
                await asyncio.sleep(self.tick_interval)
        except asyncio.CancelledError:
            pass

    def _call(self, coro) -> None:
        """Fuehrt eine Coroutine aus — auf der Hintergrund-Loop oder synchron."""
        if self._loop is not None and self._running:
            fut = asyncio.run_coroutine_threadsafe(coro, self._loop)
            fut.result(timeout=5.0)
        else:
            asyncio.run(coro)
        self._rebuild_snapshot()

    # === God-Mode-Aktionen ====================================================

    def start_round(self) -> None:
        async def _do():
            self.engine.start_round()
            await self.engine.emit_round_started()
        self._call(_do())

    def stop_round(self, result: str = "loss") -> None:
        self._call(self.engine.force_end(result))

    def kill_boss(self) -> None:
        async def _do():
            if self.engine.round and not self.engine.round.finished:
                self.engine.round.boss.hp_current = 0.0
                await self.engine.tick(0.0)  # loest Eskalation/Sieg aus
        self._call(_do())

    def spawn_boss(self, tier: int = 2) -> None:
        async def _do():
            if self.engine.round and not self.engine.round.finished:
                self.engine.round.boss = make_boss(
                    self.engine.balance, self.engine._team_base_dps(), tier=tier)
        self._call(_do())

    def create_player(self, user_id: str, username: str) -> None:
        self._call(self.bus.publish(PlayerJoinedEvent(user_id=user_id, username=username)))

    def simulate_gift(self, coin_value: int, user_id: str, username: str,
                      gift_id: int = 1, repeat_count: int = 1) -> None:
        self._call(self.bus.publish(GiftReceivedEvent(
            user_id=user_id, username=username, gift_id=gift_id, gift_name="godmode",
            coin_value=coin_value, repeat_count=repeat_count)))

    def simulate_chat(self, user_id: str, username: str, text: str = "gogo") -> None:
        self._call(self.bus.publish(ChatMessageEvent(
            user_id=user_id, username=username, text=text)))

    def give_xp(self, user_id: str, amount: int) -> None:
        async def _do():
            player = self.engine.registry.players.get(user_id)
            if player is not None:
                await self.engine._award(player, amount)
        self._call(_do())

    def apply_effect(self, effect_id: str, target: str) -> None:
        """target: 'boss' (Buff/Debuff) oder 'team' (Team-Buff)."""
        async def _do():
            rnd = self.engine.round
            if rnd is None or rnd.finished or effect_id not in DEFAULT_EFFECTS:
                return
            container = rnd.team_effects if target == "team" else rnd.boss.effects
            container.apply(DEFAULT_EFFECTS[effect_id])
        self._call(_do())

    # === Snapshot =============================================================

    def snapshot(self) -> dict:
        return self._snapshot

    def _rebuild_snapshot(self) -> None:
        e = self.engine
        rnd = e.round
        roster = e.registry.present_players()
        if rnd is None:
            self._snapshot = {
                "active": False, "players": len(roster), "log": self.log.lines()}
            return
        boss = rnd.boss
        boss_buffs = [i for i in boss.effects.active_ids()
                      if DEFAULT_EFFECTS.get(i) and DEFAULT_EFFECTS[i].kind == "buff"]
        boss_debuffs = [i for i in boss.effects.active_ids()
                        if DEFAULT_EFFECTS.get(i) and DEFAULT_EFFECTS[i].kind == "debuff"]
        top = sorted(roster, key=lambda p: p.round_damage, reverse=True)[:5]
        self._snapshot = {
            "active": not rnd.finished,
            "round_id": rnd.round_id,
            "phase": rnd.phase,
            "result": rnd.result,
            "time_remaining": round(rnd.remaining),
            "boss": {
                "name": boss.name, "tier": boss.tier, "level": boss.level,
                "hp": round(boss.hp_current), "hp_max": round(boss.hp_max),
                "hp_pct": round(100 * boss.hp_fraction),
            },
            "boss_buffs": boss_buffs,
            "boss_debuffs": boss_debuffs,
            "fortress_hp": round(max(0, rnd.fortress_hp)),
            "fortress_hp_max": round(rnd.fortress_hp_max),
            "fortress_pct": round(100 * max(0, rnd.fortress_hp) / rnd.fortress_hp_max)
            if rnd.fortress_hp_max else 0,
            "combo": rnd.combo.count,
            "team_buffs": rnd.team_effects.active_ids(),
            "players": len(roster),
            "bosses_defeated": rnd.bosses_defeated,
            "top": [{"name": p.username, "class": p.class_id, "level": p.level,
                     "damage": round(p.round_damage)} for p in top],
            "log": self.log.lines(),
        }
