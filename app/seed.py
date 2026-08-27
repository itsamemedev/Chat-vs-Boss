"""Seed-Daten: Referenzdaten, die dem Spiel-Design gehoeren.

Eine Quelle der Wahrheit:
* Klassen  -> game.defaults.CLASSES
* Settings -> game.defaults.settings_rows()  (aus der Engine-BalanceConfig abgeleitet)

Idempotent — mehrfacher Aufruf fuegt nichts doppelt ein. Gifts werden NICHT
geseedet (brauchen echte TikTok-Gift-IDs, ab Phase 5).
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import CharacterClass, Setting
from game.defaults import CLASSES, settings_rows


def status_effect_rows() -> list[dict]:
    """DB-`status_effects`-Zeilen, abgeleitet aus dem Engine-Effektkatalog."""
    from game.effects import DEFAULT_EFFECTS
    rows = []
    for e in DEFAULT_EFFECTS.values():
        dot = ({"per_tick": e.dot_per_tick, "element": e.dot_element}
               if e.dot_per_tick else None)
        rows.append({
            "id": e.id, "name": e.name, "kind": e.kind,
            "modifiers": dict(e.modifiers), "dot": dot,
            "stacking_policy": e.stacking_policy, "max_stacks": e.max_stacks,
            "duration": e.duration, "tick_interval": e.tick_interval,
        })
    return rows


def gift_rows() -> list[dict]:
    """Platzhalter-Gifts (IDs im reservierten Bereich 90xxxx).

    Echte TikTok-Gift-IDs kommen in Phase 5; diese Zeilen machen die DB
    konsistent und testbar. buff_id traegt hier den Team-Buff.
    """
    return [
        {"tiktok_gift_id": 900001, "name": "Rose (Platzhalter)", "coin_value": 1,
         "category": "basic", "action_type": "energy", "energy": 3, "xp": 1},
        {"tiktok_gift_id": 900005, "name": "Gift S (Platzhalter)", "coin_value": 5,
         "category": "small", "action_type": "attack", "xp": 2},
        {"tiktok_gift_id": 900030, "name": "Gift M (Platzhalter)", "coin_value": 30,
         "category": "rare", "action_type": "strike", "debuff_id": "vulnerability", "xp": 4},
        {"tiktok_gift_id": 900300, "name": "Gift L (Platzhalter)", "coin_value": 300,
         "category": "big", "action_type": "team_buff", "buff_id": "team_berserker", "xp": 10},
        {"tiktok_gift_id": 901500, "name": "Gift XL (Platzhalter)", "coin_value": 1500,
         "category": "huge", "action_type": "ultimate", "buff_id": "team_inferno", "xp": 25},
    ]


def seed_defaults(session: Session) -> None:
    """Fuegt fehlende Klassen, Settings, Status-Effekte und Gifts ein (idempotent)."""
    from app.models import Gift, StatusEffect

    existing_classes = {c.id for c in session.query(CharacterClass.id).all()}
    for data in CLASSES:
        if data["id"] not in existing_classes:
            session.add(CharacterClass(**data))

    existing_settings = {s.key for s in session.query(Setting.key).all()}
    for data in settings_rows():
        if data["key"] not in existing_settings:
            session.add(Setting(
                key=data["key"], value=data["value"],
                description=data.get("description", "")))

    existing_effects = {e.id for e in session.query(StatusEffect.id).all()}
    for data in status_effect_rows():
        if data["id"] not in existing_effects:
            session.add(StatusEffect(**data))
    session.flush()  # Effekte vor Gifts (FK)

    existing_gifts = {g.tiktok_gift_id for g in session.query(Gift.tiktok_gift_id).all()}
    for data in gift_rows():
        if data["tiktok_gift_id"] not in existing_gifts:
            session.add(Gift(**data))

    session.flush()
