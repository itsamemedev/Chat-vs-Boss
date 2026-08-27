"""Headless-Simulation fuer Balancing.

Erzeugt virtuelle Zuschauer, treibt Joins/Chat/Gifts mit konfigurierbaren Raten
und fuehrt viele Runden ueber den Tick-Loop aus — ohne Echtzeit, ohne DB, ohne
Rendering. Reproduzierbar (seeded RNG).

Direktaufruf:  python -m game.simulation
"""

from __future__ import annotations

import argparse
import asyncio
import random
import statistics
from dataclasses import dataclass, field

from app.eventbus import EventBus
from app.events import ChatMessageEvent, GiftReceivedEvent, PlayerJoinedEvent
from game.balance import BalanceConfig
from game.engine import GameEngine, RoundSummary


@dataclass
class SimConfig:
    n_viewers: int = 120
    active_chatters: int = 20
    chat_rate_per_active_per_min: float = 12.0
    gift_rate_per_min: float = 6.0
    avg_coin_value: float = 8.0
    rounds: int = 100
    dt: float = 1.0
    seed: int = 1234


@dataclass
class SimResult:
    rounds: int
    wins: int
    avg_duration: float
    avg_bosses: float
    avg_boss_hp: float
    avg_active: float
    level_avg: float
    level_max: int
    class_distribution: dict[str, int] = field(default_factory=dict)
    summaries: list[RoundSummary] = field(default_factory=list)

    @property
    def win_rate(self) -> float:
        return self.wins / self.rounds if self.rounds else 0.0


async def run_simulation(config: SimConfig,
                         balance: BalanceConfig | None = None) -> SimResult:
    balance = balance or BalanceConfig()
    bus = EventBus()
    engine = GameEngine(bus, balance)
    rng = random.Random(config.seed)

    viewers = [f"uid_{i}" for i in range(config.n_viewers)]
    chatters = viewers[:config.active_chatters]
    for i, uid in enumerate(viewers):
        await bus.publish(PlayerJoinedEvent(user_id=uid, username=f"viewer{i}"))

    summaries: list[RoundSummary] = []
    for _ in range(config.rounds):
        engine.start_round()
        await engine.emit_round_started()
        summary: RoundSummary | None = None
        while engine.round is not None and not engine.round.finished:
            await _inject(bus, rng, config, chatters, viewers)
            summary = await engine.tick(config.dt)
        if summary is not None:
            summaries.append(summary)

    wins = sum(1 for s in summaries if s.result == "win")
    levels = [p.level for p in engine.registry.players.values()]
    return SimResult(
        rounds=len(summaries), wins=wins,
        avg_duration=statistics.mean(s.duration for s in summaries) if summaries else 0,
        avg_bosses=statistics.mean(s.bosses_defeated for s in summaries) if summaries else 0,
        avg_boss_hp=statistics.mean(s.boss_hp_max for s in summaries) if summaries else 0,
        avg_active=statistics.mean(s.active_players for s in summaries) if summaries else 0,
        level_avg=statistics.mean(levels) if levels else 0,
        level_max=max(levels) if levels else 0,
        class_distribution=dict(engine.registry.class_counts),
        summaries=summaries)


async def _inject(bus: EventBus, rng: random.Random, config: SimConfig,
                  chatters: list[str], viewers: list[str]) -> None:
    # Erwartete Chats in diesem dt.
    exp_chats = len(chatters) * (config.chat_rate_per_active_per_min / 60.0) * config.dt
    for _ in range(_poisson(rng, exp_chats)):
        uid = rng.choice(chatters)
        await bus.publish(ChatMessageEvent(
            user_id=uid, username=uid, text=f"msg{rng.randint(0, 9999)}"))

    exp_gifts = (config.gift_rate_per_min / 60.0) * config.dt
    for _ in range(_poisson(rng, exp_gifts)):
        uid = rng.choice(viewers)
        coin = max(1, int(rng.expovariate(1.0 / config.avg_coin_value)))
        await bus.publish(GiftReceivedEvent(
            user_id=uid, username=uid, gift_id=1, gift_name="Gift",
            repeat_count=1, coin_value=coin))


def _poisson(rng: random.Random, lam: float) -> int:
    """Kleiner Poisson-Sampler (Knuth) fuer erwartete Ereigniszahl lam."""
    if lam <= 0:
        return 0
    import math
    target = math.exp(-lam)
    k, prod = 0, 1.0
    while True:
        prod *= rng.random()
        if prod <= target:
            return k
        k += 1


def _print_report(title: str, r: SimResult) -> None:
    print(f"\n=== {title} ===")
    print(f"Runden:            {r.rounds}")
    print(f"Win-Rate:          {r.win_rate:.1%}")
    print(f"Ø Dauer:           {r.avg_duration:.0f}s")
    print(f"Ø Bosse besiegt:   {r.avg_bosses:.2f}")
    print(f"Ø Boss-HP:         {r.avg_boss_hp:,.0f}")
    print(f"Ø aktive Spieler:  {r.avg_active:.0f}")
    print(f"Level Ø / max:     {r.level_avg:.1f} / {r.level_max}")
    print(f"Klassenverteilung: {r.class_distribution}")


async def _amain() -> None:
    parser = argparse.ArgumentParser(description="Balancing-Simulation")
    parser.add_argument("--rounds", type=int, default=100)
    parser.add_argument("--viewers", type=int, default=120)
    parser.add_argument("--sweep", action="store_true",
                        help="Aktivitaets-Sweep (tot/mittel/aktiv)")
    args = parser.parse_args()

    base = SimConfig(rounds=args.rounds, n_viewers=args.viewers)
    _print_report("Standard", await run_simulation(base))

    if args.sweep:
        dead = SimConfig(rounds=args.rounds, n_viewers=args.viewers,
                         active_chatters=2, chat_rate_per_active_per_min=3,
                         gift_rate_per_min=0)
        active = SimConfig(rounds=args.rounds, n_viewers=args.viewers,
                           active_chatters=40, chat_rate_per_active_per_min=20,
                           gift_rate_per_min=20)
        _print_report("Toter Chat (kaum Aktivitaet)", await run_simulation(dead))
        _print_report("Sehr aktiver Chat", await run_simulation(active))


def main() -> None:
    asyncio.run(_amain())


if __name__ == "__main__":
    main()
