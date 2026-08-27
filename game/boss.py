"""Laufzeit-Boss + einfache, deterministische KI.

Die KI reagiert auf den Chat-Zustand (Team-DPS relativ zur Boss-HP) und den
eigenen HP-Stand, indem sie Buffs (als Status-Effekte auf sich selbst) setzt.
Kein ML — eine transparente Utility-Logik.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from game.balance import BalanceConfig
from game.combat import mitigation
from game.effects import DEFAULT_EFFECTS, EffectContainer


@dataclass
class RuntimeBoss:
    boss_id: str
    name: str
    tier: int
    level: int
    hp_max: float
    hp_current: float
    atk: float
    defense: float
    effects: EffectContainer = field(default_factory=EffectContainer)

    @property
    def alive(self) -> bool:
        return self.hp_current > 0

    @property
    def hp_fraction(self) -> float:
        return self.hp_current / self.hp_max if self.hp_max > 0 else 0.0

    def effective_defense(self) -> float:
        return self.defense * self.effects.stat_multiplier("defense")

    def effective_atk(self) -> float:
        return self.atk * self.effects.stat_multiplier("atk")

    def incoming_multiplier(self) -> float:
        """Erhaltener-Schaden-Multiplikator (Vulnerability etc.)."""
        return max(0.0, 1.0 + self.effects.additive("damage_taken"))

    def take_damage(self, amount: float) -> float:
        dealt = min(self.hp_current, max(0.0, amount))
        self.hp_current -= dealt
        return dealt

    def heal(self, amount: float) -> None:
        self.hp_current = min(self.hp_max, self.hp_current + amount)


class BossAI:
    """Setzt Buffs anhand der Kampflage. `decide` wird periodisch aufgerufen."""

    def __init__(self, balance: BalanceConfig):
        self.balance = balance

    def decide(self, boss: RuntimeBoss, team_dps: float, phase: str) -> list[str]:
        applied: list[str] = []

        # Hoher Team-DPS -> EINE defensive Reaktion (nicht stapeln, sonst
        # wird Aktivitaet ueberbestraft).
        threat = team_dps / boss.hp_max if boss.hp_max > 0 else 0.0
        if threat > 0.010 and "iron_skin" not in boss.effects \
                and "regeneration" not in boss.effects:
            choice = "regeneration" if boss.hp_fraction < 0.6 else "iron_skin"
            boss.effects.apply(DEFAULT_EFFECTS[choice])
            applied.append(choice)

        # Phasen-Buff.
        if phase in ("enrage", "last_stand", "frenzy") and "enrage" not in boss.effects:
            boss.effects.apply(DEFAULT_EFFECTS["enrage"])
            applied.append("enrage")

        # Niedrige HP -> Berserk (Angriff, kein Ueberleben -> invertiert Anreiz nicht).
        if boss.hp_fraction < 0.25 and "berserk" not in boss.effects:
            boss.effects.apply(DEFAULT_EFFECTS["berserk"])
            applied.append("berserk")

        return applied


def make_boss(balance: BalanceConfig, team_base_dps: float, tier: int = 2,
              level: int = 1) -> RuntimeBoss:
    """Erzeugt einen Boss mit Ziel-Clear-Zeit-Skalierung (selbstnormalisierend).

    HP = Team-Basis-DPS * Mitigation * Referenz-Combo * Ziel-Clear-Sekunden.
    Dadurch bleibt die Clear-Zeit ~konstant, egal wie gross/hoch-levelig das
    Roster ist. Aktivitaet (Combo/Gifts) ueber der Referenz -> schneller Clear;
    darunter (toter Chat) -> Timeout/Festungs-Verlust.
    """
    defense = balance.boss_base_def
    atk = balance.boss_base_atk
    mit = mitigation(defense, balance.armor_constant)
    hp = (team_base_dps * mit
          * balance.boss_reference_combo * balance.boss_target_clear_sec)
    hp = max(balance.boss_hp_floor, hp)
    if tier > 2:
        hp *= balance.escalation_tier_hp_mult ** (tier - 2)
        atk *= balance.escalation_tier_atk_mult ** (tier - 2)
    names = {1: "Späher", 2: "Ashen Warden", 3: "Elite Warden", 4: "Warden Prime"}
    return RuntimeBoss(
        boss_id=f"warden_t{tier}", name=names.get(tier, "Warden"), tier=tier,
        level=level, hp_max=hp, hp_current=hp, atk=atk, defense=defense)


__all__ = ["RuntimeBoss", "BossAI", "make_boss", "mitigation"]
