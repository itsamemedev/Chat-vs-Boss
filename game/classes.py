"""Klassendefinitionen + Stat-Ableitung.

Eine Quelle der Wahrheit: die Klassen-Defaults aus `app.seed`. Hier werden sie
in typisierte `ClassDef`-Objekte gehoben und Stats aus Klasse + Level abgeleitet.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from game.defaults import CLASSES

_STAT_KEYS = ("hp", "atk", "defense", "spd", "crit_chance", "crit_dmg", "energy", "magic")


@dataclass(frozen=True)
class ClassDef:
    id: str
    name: str
    role: str
    base_stats: dict[str, float]
    growth: dict[str, float]
    signature_debuff: str | None = None


@dataclass
class RuntimeStats:
    hp_max: float = 0.0
    atk: float = 0.0
    defense: float = 0.0
    spd: float = 0.0
    crit_chance: float = 0.0
    crit_dmg: float = 1.5
    energy: float = 0.0
    magic: float = 0.0


def load_class_defs() -> dict[str, ClassDef]:
    defs: dict[str, ClassDef] = {}
    for row in CLASSES:
        defs[row["id"]] = ClassDef(
            id=row["id"], name=row["name"], role=row["role"],
            base_stats=dict(row["base_stats"]), growth=dict(row["growth"]),
            signature_debuff=row.get("signature_debuff"),
        )
    return defs


def derive_stats(class_def: ClassDef, level: int) -> RuntimeStats:
    """Stat-Snapshot = base + growth * (level - 1). Keine manuelle Punktevergabe."""
    def value(key: str, default: float = 0.0) -> float:
        base = class_def.base_stats.get(key, default)
        grow = class_def.growth.get(key, 0.0)
        return base + grow * (level - 1)

    return RuntimeStats(
        hp_max=value("hp"),
        atk=value("atk"),
        defense=value("defense"),
        spd=value("spd"),
        crit_chance=class_def.base_stats.get("crit_chance", 0.0)
        + class_def.growth.get("crit_chance", 0.0) * (level - 1),
        crit_dmg=class_def.base_stats.get("crit_dmg", 1.5),
        energy=value("energy"),
        magic=value("magic"),
    )
