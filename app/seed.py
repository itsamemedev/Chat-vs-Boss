"""Seed-Daten: Referenzdaten, die dem Spiel-Design gehoeren.

Idempotent — mehrfacher Aufruf fuegt nichts doppelt ein. Alle Werte sind
Vorschlaege und spaeter ueber das Dashboard / die `settings`-Tabelle tunebar.
Gifts werden NICHT geseedet (brauchen echte TikTok-Gift-IDs, ab Phase 5).
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import CharacterClass, Setting

# --- 6 Kernklassen (base = Level 1, growth = pro Level) -----------------------
# stats: hp, atk, defense, spd, crit_chance, crit_dmg, energy, magic
_CLASSES: list[dict] = [
    {
        "id": "warrior", "name": "Krieger", "role": "bruiser",
        "signature_debuff": "armor_break",
        "base_stats": {"hp": 120, "atk": 14, "defense": 12, "spd": 8,
                       "crit_chance": 0.05, "crit_dmg": 1.5, "energy": 100, "magic": 0},
        "growth": {"hp": 18, "atk": 3, "defense": 3, "spd": 0.5},
    },
    {
        "id": "mage", "name": "Magier", "role": "burst",
        "signature_debuff": "burn",
        "base_stats": {"hp": 70, "atk": 20, "defense": 5, "spd": 9,
                       "crit_chance": 0.08, "crit_dmg": 1.6, "energy": 120, "magic": 20},
        "growth": {"hp": 9, "atk": 5, "defense": 1, "magic": 4},
    },
    {
        "id": "hunter", "name": "Jaeger", "role": "sustained_dps",
        "signature_debuff": "bleed",
        "base_stats": {"hp": 90, "atk": 16, "defense": 7, "spd": 12,
                       "crit_chance": 0.18, "crit_dmg": 1.7, "energy": 100, "magic": 0},
        "growth": {"hp": 12, "atk": 4, "defense": 2, "spd": 1},
    },
    {
        "id": "paladin", "name": "Paladin", "role": "tank_support",
        "signature_debuff": None,
        "base_stats": {"hp": 130, "atk": 11, "defense": 14, "spd": 7,
                       "crit_chance": 0.04, "crit_dmg": 1.5, "energy": 110, "magic": 8},
        "growth": {"hp": 20, "atk": 2, "defense": 3, "spd": 0.4},
    },
    {
        "id": "assassin", "name": "Assassine", "role": "burst_execute",
        "signature_debuff": "poison",
        "base_stats": {"hp": 65, "atk": 22, "defense": 4, "spd": 14,
                       "crit_chance": 0.30, "crit_dmg": 2.0, "energy": 100, "magic": 0},
        "growth": {"hp": 8, "atk": 5, "defense": 1, "spd": 1},
    },
    {
        "id": "support", "name": "Support", "role": "support_heal",
        "signature_debuff": "vulnerability",
        "base_stats": {"hp": 80, "atk": 8, "defense": 8, "spd": 10,
                       "crit_chance": 0.05, "crit_dmg": 1.5, "energy": 130, "magic": 15},
        "growth": {"hp": 11, "atk": 1, "defense": 2, "magic": 3},
    },
]

# --- Default-Settings (Balancing/Timing, alle Vorschlaege) --------------------
_SETTINGS: list[dict] = [
    {"key": "round.duration_sec", "value": 300, "description": "Rundenlaenge in Sekunden"},
    {"key": "round.phase_timings", "description": "Sekunden verbleibend -> Phase",
     "value": {"300": "spawn", "240": "aggression", "180": "special",
               "120": "enrage", "60": "last_stand", "30": "frenzy"}},
    {"key": "boss.hp_base", "value": 5000, "description": "Boss-HP Grundwert"},
    {"key": "boss.hp_scale_k", "value": 1.0, "description": "Skalierungsfaktor k"},
    {"key": "boss.hp_scale_exp", "value": 0.85, "description": "Sublinearer Exponent"},
    {"key": "xp.curve_factor", "value": 60, "description": "xp(L) = factor * L^exp"},
    {"key": "xp.curve_exp", "value": 1.5, "description": "Exponent der Levelkurve"},
    {"key": "xp.chat_per_message", "value": 2, "description": "XP pro Chat-Nachricht"},
    {"key": "xp.chat_cooldown_sec", "value": 8, "description": "Cooldown pro User"},
    {"key": "xp.chat_max_per_min", "value": 15, "description": "XP-Cap Chat/Minute"},
    {"key": "combo.window_sec", "value": 4.0, "description": "Combo-Fenster"},
    {"key": "combo.milestones", "description": "Combo -> Team-Damage-Multiplikator",
     "value": {"5": 1.15, "10": 1.3, "25": 1.6, "50": 2.0, "100": 2.5}},
    {"key": "gift.damage_exp", "value": 0.7, "description": "dmg = base * coin_value^exp"},
    {"key": "class.balance_soft_cap", "value": 0.28,
     "description": "Max. Anteil einer Klasse am aktiven Roster"},
]


def seed_defaults(session: Session) -> None:
    """Fuegt fehlende Klassen und Settings ein. Bestehende bleiben unveraendert."""
    existing_classes = {c.id for c in session.query(CharacterClass.id).all()}
    for data in _CLASSES:
        if data["id"] not in existing_classes:
            session.add(CharacterClass(**data))

    existing_settings = {s.key for s in session.query(Setting.key).all()}
    for data in _SETTINGS:
        if data["key"] not in existing_settings:
            session.add(Setting(
                key=data["key"], value=data["value"],
                description=data.get("description", "")))

    session.flush()
