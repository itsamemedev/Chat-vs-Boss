"""Reine Spieldaten-Bruecke (keine ORM-Abhaengigkeit).

* CLASSES        — einzige Quelle der Wahrheit fuer Klassendefinitionen.
* settings_rows()— erzeugt die DB-`settings`-Zeilen AUS der `BalanceConfig`,
                   damit Engine-Balance und DB/Dashboard nie auseinanderdriften.

`app.seed` baut daraus die DB-Zeilen; die Engine liest CLASSES direkt
(DB-frei, deterministisch). Alle Zahlen sind Vorschlaege, ueber Dashboard tunebar.
"""

from __future__ import annotations

from game.balance import BalanceConfig

# stats: hp, atk, defense, spd, crit_chance, crit_dmg, energy, magic
CLASSES: list[dict] = [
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


def settings_rows(balance: BalanceConfig | None = None) -> list[dict]:
    """DB-`settings`-Zeilen, abgeleitet aus der BalanceConfig (eine Quelle)."""
    b = balance or BalanceConfig()
    phase_timings = {str(int(t)): name for t, name in b.phase_timings}
    combo_milestones = {str(k): v for k, v in b.combo_milestones}
    rows = [
        ("round.duration_sec", b.round_duration_sec, "Rundenlaenge in Sekunden"),
        ("round.phase_timings", phase_timings, "Sekunden verbleibend -> Phase"),
        ("boss.hp_floor", b.boss_hp_floor, "Minimale Boss-HP"),
        ("boss.target_clear_sec", b.boss_target_clear_sec, "Ziel-Clear-Zeit"),
        ("boss.reference_combo", b.boss_reference_combo, "Referenz-Combo fuer HP-Skalierung"),
        ("boss.base_atk", b.boss_base_atk, "Boss-Grundangriff"),
        ("boss.base_def", b.boss_base_def, "Boss-Grundverteidigung"),
        ("boss.escalation_hp_mult", b.escalation_tier_hp_mult, "HP-Faktor je Eskalation"),
        ("boss.escalation_atk_mult", b.escalation_tier_atk_mult, "ATK-Faktor je Eskalation"),
        ("fortress.hp_base", b.fortress_hp_base, "Festungs-HP Grundwert"),
        ("fortress.hp_per_player", b.fortress_hp_per_player, "Festungs-HP je Spieler"),
        ("fortress.defense", b.fortress_defense, "Festungs-Verteidigung"),
        ("combat.dps_coef", b.dps_coef, "Passiv-DPS-Faktor der Armee"),
        ("combat.armor_constant", b.armor_constant, "Mitigation-Konstante"),
        ("xp.curve_factor", b.xp_curve_factor, "xp(L) = factor * L^exp"),
        ("xp.curve_exp", b.xp_curve_exp, "Exponent der Levelkurve"),
        ("xp.chat_per_message", b.xp_chat_per_message, "XP pro Chat-Nachricht"),
        ("xp.chat_cooldown_sec", b.xp_chat_cooldown_sec, "Cooldown pro User"),
        ("xp.chat_max_per_min", b.xp_chat_max_per_min, "XP-Cap Chat/Minute"),
        ("xp.round_played", b.xp_round_played, "XP fuer Teilnahme"),
        ("xp.round_win", b.xp_win, "XP fuer Sieg"),
        ("xp.mvp", b.xp_mvp, "XP fuer MVP"),
        ("combo.window_sec", b.combo_window_sec, "Combo-Fenster"),
        ("combo.milestones", combo_milestones, "Combo -> Team-Damage-Multiplikator"),
        ("gift.damage_base", b.gift_damage_base, "Gift-Grundschaden"),
        ("gift.damage_exp", b.gift_damage_exp, "dmg = base * coin_value^exp"),
        ("gift.damage_cap", b.gift_damage_cap, "Schadenskappe pro Gift-Event"),
        ("combo.teambuff_at", b.combo_teambuff_at, "Combo-Schwelle -> Team-Buff"),
        ("combo.teambuff_id", b.combo_teambuff_id, "Team-Buff bei Combo-Schwelle"),
        ("class.balance_soft_cap", b.class_soft_cap, "Max. Klassenanteil am Roster"),
    ]
    return [{"key": k, "value": v, "description": d} for k, v, d in rows]
