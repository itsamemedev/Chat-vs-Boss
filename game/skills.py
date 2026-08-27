"""Skill-Freischaltung.

Skills werden automatisch anhand des Levels freigeschaltet (klassenabhaengig).
In Phase 3 werden Freischaltungen nur erfasst; die konkreten Skill-Kampfeffekte
kommen in spaeteren Phasen (Gift-Trigger in Phase 4, Rendering-Trigger spaeter).
"""

from __future__ import annotations

# Level -> Slot-Bezeichnung (Vorschlag, deckt sich mit dem GDD)
SKILL_UNLOCK_LEVELS: dict[int, str] = {
    1: "basic_attack",
    3: "skill_1",
    5: "skill_2",
    8: "power_skill",
    12: "ultimate",
    20: "advanced",
}


def unlocked_slots(level: int) -> list[str]:
    """Alle bis `level` freigeschalteten Skill-Slots."""
    return [slot for lvl, slot in sorted(SKILL_UNLOCK_LEVELS.items()) if level >= lvl]


def newly_unlocked(old_level: int, new_level: int) -> list[str]:
    """Slots, die durch den Aufstieg old_level -> new_level neu dazukommen."""
    return [slot for lvl, slot in sorted(SKILL_UNLOCK_LEVELS.items())
            if old_level < lvl <= new_level]
