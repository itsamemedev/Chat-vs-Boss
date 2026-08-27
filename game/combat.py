"""Reine Combat-Mathematik (keine Seiteneffekte, leicht testbar).

Crit wird als Erwartungswert modelliert (kein RNG in der Engine) -> die
Combat-Simulation ist deterministisch und reproduzierbar. Diskrete Zufalls-
ereignisse (Zuschauerverhalten) leben ausschliesslich im Simulations-Treiber.
"""

from __future__ import annotations


def mitigation(defense: float, armor_constant: float = 100.0) -> float:
    """Schadensdurchlass 0..1 nach Ruestung. defense=0 -> 1.0 (voller Schaden)."""
    d = max(0.0, defense)
    return armor_constant / (armor_constant + d)


def expected_hit(atk: float, crit_chance: float, crit_dmg: float) -> float:
    """Erwarteter Schaden pro Angriff inkl. Crit-Erwartungswert."""
    crit_chance = min(max(crit_chance, 0.0), 1.0)
    return atk * (1.0 + crit_chance * (crit_dmg - 1.0))


def player_dps(atk: float, crit_chance: float, crit_dmg: float, dps_coef: float) -> float:
    """Passiver Dauerschaden eines Spielers (pro Sekunde, vor Mitigation)."""
    return expected_hit(atk, crit_chance, crit_dmg) * dps_coef
