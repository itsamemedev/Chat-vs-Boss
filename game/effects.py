"""Status-Effekt-System (Buffs, Debuffs, Team-Buffs).

Ein einheitliches Modell mit Stacking-Policies und DoT/HoT. Wird auf Boss,
Spieler und Team gleichermassen angewandt.

Stacking-Policies:
* none            -> vorhandener Effekt bleibt, neuer wird ignoriert
* refresh         -> Restdauer wird auf volle Dauer zurueckgesetzt
* stack_duration  -> Restdauer wird addiert (Intensitaet bleibt 1)
* stack_intensity -> Stacks +1 (bis max_stacks), Restdauer wird aufgefrischt

Modifiers sind additive Bruchteile pro Stack:
    stat_multiplier("defense") = 1 + sum(mod["defense"] * stacks)
z. B. armor_break {"defense": -0.2}, 2 Stacks -> defense * 0.6
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class EffectDef:
    id: str
    name: str
    kind: str                       # "buff" | "debuff"
    modifiers: dict[str, float] = field(default_factory=dict)
    dot_per_tick: float = 0.0       # Schaden (debuff) bzw. Heilung (buff) pro Tick
    dot_element: str | None = None
    stacking_policy: str = "none"
    max_stacks: int = 1
    duration: float = 0.0
    tick_interval: float = 1.0


@dataclass
class ActiveEffect:
    defn: EffectDef
    remaining: float
    stacks: int = 1
    _accum: float = 0.0             # Zeit seit letztem Tick


class EffectContainer:
    """Verwaltet aktive Effekte eines Ziels."""

    def __init__(self) -> None:
        self._effects: dict[str, ActiveEffect] = {}

    def __contains__(self, effect_id: str) -> bool:
        return effect_id in self._effects

    def __len__(self) -> int:
        return len(self._effects)

    def active_ids(self) -> list[str]:
        return list(self._effects.keys())

    def stacks_of(self, effect_id: str) -> int:
        eff = self._effects.get(effect_id)
        return eff.stacks if eff else 0

    def apply(self, defn: EffectDef) -> None:
        existing = self._effects.get(defn.id)
        if existing is None:
            self._effects[defn.id] = ActiveEffect(defn=defn, remaining=defn.duration, stacks=1)
            return

        policy = defn.stacking_policy
        if policy == "none":
            return
        if policy == "refresh":
            existing.remaining = defn.duration
        elif policy == "stack_duration":
            existing.remaining += defn.duration
        elif policy == "stack_intensity":
            existing.stacks = min(existing.stacks + 1, defn.max_stacks)
            existing.remaining = defn.duration
        else:  # unbekannt -> wie refresh
            existing.remaining = defn.duration

    def tick(self, dt: float) -> float:
        """Laesst die Zeit vergehen. Gibt aufsummierten DoT/HoT-Betrag zurueck.

        Positiver Rueckgabewert = Schaden (debuffs), Heilung wird separat ueber
        das Vorzeichen von dot_per_tick eines Buffs modelliert (Aufrufer entscheidet).
        """
        total = 0.0
        expired: list[str] = []
        for eff in self._effects.values():
            if eff.defn.dot_per_tick:
                eff._accum += dt
                interval = eff.defn.tick_interval or 1.0
                while eff._accum >= interval:
                    eff._accum -= interval
                    total += eff.defn.dot_per_tick * eff.stacks
            eff.remaining -= dt
            if eff.remaining <= 0:
                expired.append(eff.defn.id)
        for eid in expired:
            del self._effects[eid]
        return total

    def stat_multiplier(self, stat: str) -> float:
        mult = 1.0
        for eff in self._effects.values():
            mod = eff.defn.modifiers.get(stat)
            if mod:
                mult += mod * eff.stacks
        return max(0.0, mult)

    def additive(self, stat: str) -> float:
        """Additive Modifiers (z. B. damage_taken), Summe ueber Stacks."""
        total = 0.0
        for eff in self._effects.values():
            mod = eff.defn.modifiers.get(stat)
            if mod:
                total += mod * eff.stacks
        return total


# --- Standard-Effektkatalog (Vorschlag; erweiterbar / spaeter DB-getrieben) ---

DEFAULT_EFFECTS: dict[str, EffectDef] = {
    # Debuffs (Spieler -> Boss)
    "burn": EffectDef("burn", "Burn", "debuff", dot_per_tick=14, dot_element="fire",
                      stacking_policy="refresh", max_stacks=1, duration=6.0),
    "bleed": EffectDef("bleed", "Bleed", "debuff", dot_per_tick=8, dot_element="physical",
                       stacking_policy="stack_intensity", max_stacks=5, duration=8.0),
    "poison": EffectDef("poison", "Poison", "debuff", dot_per_tick=6, dot_element="poison",
                        stacking_policy="stack_intensity", max_stacks=8, duration=10.0),
    "freeze": EffectDef("freeze", "Freeze", "debuff", modifiers={"spd": -0.5},
                        stacking_policy="refresh", duration=3.0),
    "shock": EffectDef("shock", "Shock", "debuff", modifiers={"crit_taken": 0.15},
                       stacking_policy="refresh", duration=5.0),
    "slow": EffectDef("slow", "Slow", "debuff", modifiers={"spd": -0.25},
                      stacking_policy="refresh", duration=5.0),
    "vulnerability": EffectDef("vulnerability", "Vulnerability", "debuff",
                               modifiers={"damage_taken": 0.30},
                               stacking_policy="refresh", duration=6.0),
    "armor_break": EffectDef("armor_break", "Armor Break", "debuff",
                             modifiers={"defense": -0.20},
                             stacking_policy="stack_intensity", max_stacks=3, duration=8.0),
    # Boss-Buffs
    "enrage": EffectDef("enrage", "Enrage", "buff", modifiers={"atk": 0.30},
                        stacking_policy="refresh", duration=999.0),
    "iron_skin": EffectDef("iron_skin", "Iron Skin", "buff", modifiers={"defense": 0.25},
                           stacking_policy="refresh", duration=12.0),
    "regeneration": EffectDef("regeneration", "Regeneration", "buff", dot_per_tick=-22,
                              stacking_policy="refresh", duration=12.0),
    "berserk": EffectDef("berserk", "Berserk", "buff", modifiers={"atk": 0.50},
                         stacking_policy="refresh", duration=999.0),
    # Team-Buffs
    "team_berserker": EffectDef("team_berserker", "Berserker", "buff",
                                modifiers={"team_dmg": 0.25}, stacking_policy="refresh",
                                duration=15.0),
    "team_shield": EffectDef("team_shield", "Shield", "buff",
                             modifiers={"fortress_dmg_taken": -0.30},
                             stacking_policy="refresh", duration=15.0),
    "team_healing": EffectDef("team_healing", "Healing", "buff", dot_per_tick=-40,
                              stacking_policy="refresh", duration=10.0, tick_interval=1.0),
    "team_gold_rush": EffectDef("team_gold_rush", "Gold Rush", "buff",
                                modifiers={"xp_mult": 0.5}, stacking_policy="refresh",
                                duration=30.0),
    "team_inferno": EffectDef("team_inferno", "Inferno", "buff",
                              modifiers={"team_dmg": 0.40}, stacking_policy="refresh",
                              duration=12.0),
}
