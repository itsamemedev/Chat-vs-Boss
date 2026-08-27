"""Laufzeit-Runde: Timer, Phasen, Festungs-HP, Combo, Ergebnis.

Die eigentliche Tick-Logik (Kampfaufloesung, Eskalation, XP-Verteilung) liegt in
der Engine (`game.engine`), damit die Runde ein schlanker Zustandscontainer bleibt.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from game.balance import BalanceConfig
from game.boss import RuntimeBoss
from game.effects import EffectContainer


@dataclass
class ComboState:
    count: int = 0
    last_hit_at: float = -1e9

    def register(self, now: float, window: float) -> None:
        if now - self.last_hit_at > window:
            self.count = 0
        self.count += 1
        self.last_hit_at = now

    def decay_if_expired(self, now: float, window: float) -> None:
        if now - self.last_hit_at > window and self.count > 0:
            self.count = 0


@dataclass
class RuntimeRound:
    round_id: int
    balance: BalanceConfig
    boss: RuntimeBoss
    fortress_hp_max: float
    fortress_hp: float
    duration: float
    elapsed: float = 0.0
    phase: str = "spawn"
    combo: ComboState = field(default_factory=ComboState)
    team_effects: EffectContainer = field(default_factory=EffectContainer)
    bosses_defeated: int = 0
    result: str | None = None

    @property
    def remaining(self) -> float:
        return max(0.0, self.duration - self.elapsed)

    @property
    def finished(self) -> bool:
        return self.result is not None

    def combo_multiplier(self) -> float:
        return self.balance.combo_multiplier(self.combo.count)

    def team_damage_multiplier(self) -> float:
        return max(0.0, 1.0 + self.team_effects.additive("team_dmg"))

    def fortress_damage_multiplier(self) -> float:
        return max(0.0, 1.0 + self.team_effects.additive("fortress_dmg_taken"))
