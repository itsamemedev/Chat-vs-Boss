"""Zentrale Balancing-Konfiguration.

Alle Gameplay-Konstanten an EINER Stelle. Diese Defaults sind die kanonischen
Werte; die `settings`-Tabelle (Phase 2) spiegelt sie fuer Dashboard/DB. Ein Test
(`test_balance_consistency`) stellt sicher, dass beide nicht auseinanderdriften.

Die Engine ist DB-frei: sie bekommt eine `BalanceConfig` injiziert. In der
Simulation werden Defaults benutzt; spaeter kann das Dashboard Werte ueberschreiben.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class BalanceConfig:
    # --- Runde / Phasen ---
    round_duration_sec: float = 300.0
    # (verbleibende Sekunden -> Phasenname), absteigend
    phase_timings: tuple[tuple[float, str], ...] = (
        (300.0, "spawn"),
        (240.0, "aggression"),
        (180.0, "special"),
        (120.0, "enrage"),
        (60.0, "last_stand"),
        (30.0, "frenzy"),
    )
    phase_boss_dmg_mult: dict[str, float] = field(default_factory=lambda: {
        "spawn": 1.0, "aggression": 1.1, "special": 1.1,
        "enrage": 1.3, "last_stand": 1.3, "frenzy": 1.3,
    })
    frenzy_attack_rate: float = 2.0

    # --- Boss ---
    # Boss-HP skaliert selbstnormalisierend an der Team-DPS (Ziel-Clear-Zeit),
    # nicht an der ueber Runden wachsenden Level-Summe -> kein Runaway.
    boss_hp_floor: float = 1500.0
    boss_target_clear_sec: float = 210.0
    boss_reference_combo: float = 1.6
    boss_base_atk: float = 40.0
    boss_base_def: float = 22.0
    escalation_min_remaining_sec: float = 30.0
    escalation_tier_hp_mult: float = 1.5
    escalation_tier_atk_mult: float = 1.25

    # --- Festung (Team-HP) ---
    fortress_hp_base: float = 5000.0
    fortress_hp_per_player: float = 42.0
    fortress_defense: float = 30.0

    # --- Combat ---
    dps_coef: float = 0.55            # Passiv-DPS-Faktor der "Armee"
    armor_constant: float = 100.0     # Mitigation = C / (C + defense)
    gift_damage_exp: float = 0.7      # generischer Gift-Burst: base * value^exp
    gift_damage_base: float = 25.0    # Basisschaden vor Wert-Skalierung
    gift_damage_cap: float = 6000.0   # Schadenskappe pro Gift-Event

    # --- Team-Buffs / Combo-Trigger ---
    combo_teambuff_at: int = 25       # Combo-Schwelle -> Team-Buff
    combo_teambuff_id: str = "team_berserker"

    # --- XP / Level ---
    xp_curve_factor: float = 60.0     # xp(L) = factor * L^exp  (fuer L -> L+1)
    xp_curve_exp: float = 1.5
    xp_chat_per_message: int = 2
    xp_chat_cooldown_sec: float = 8.0
    xp_chat_max_per_min: int = 15
    xp_per_damage_coef: float = 3.0   # Rundenende: coef * log10(1 + round_damage)
    xp_round_played: int = 20
    xp_win: int = 50
    xp_mvp: int = 100

    # --- Combo ---
    combo_window_sec: float = 4.0
    combo_milestones: tuple[tuple[int, float], ...] = (
        (5, 1.15), (10, 1.3), (25, 1.6), (50, 2.0), (100, 2.5),
    )

    # --- Klassen-Balancing ---
    class_soft_cap: float = 0.28

    def phase_for_remaining(self, remaining: float) -> str:
        """Aktuelle Phase anhand verbleibender Sekunden."""
        current = self.phase_timings[0][1]
        for threshold, name in self.phase_timings:
            if remaining <= threshold:
                current = name
        return current

    def combo_multiplier(self, combo: int) -> float:
        mult = 1.0
        for threshold, value in self.combo_milestones:
            if combo >= threshold:
                mult = value
        return mult
