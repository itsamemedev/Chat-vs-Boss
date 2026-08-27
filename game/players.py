"""Laufzeit-Spieler + Registry (Klassenvergabe, XP/Level, Anti-Spam).

Die Registry haelt In-Memory-Spieler (schnell, DB-frei). Persistenz wird spaeter
ueber einen separaten Adapter angebunden (Integration).
"""

from __future__ import annotations

import hashlib
import math
from collections import Counter
from dataclasses import dataclass, field

from game.balance import BalanceConfig
from game.classes import ClassDef, RuntimeStats, derive_stats, load_class_defs
from game.skills import newly_unlocked


def xp_to_next(level: int, balance: BalanceConfig) -> int:
    """XP-Bedarf fuer level -> level+1."""
    return round(balance.xp_curve_factor * (level ** balance.xp_curve_exp))


def _stable_hash(text: str) -> int:
    return int(hashlib.sha1(text.encode("utf-8")).hexdigest(), 16)


@dataclass
class RuntimePlayer:
    user_id: str
    username: str
    class_id: str
    level: int = 1
    xp: int = 0
    stats: RuntimeStats = field(default_factory=RuntimeStats)
    present: bool = True

    # Rundenbeitraege (fuer MVP; werden pro Runde zurueckgesetzt)
    round_damage: float = 0.0
    round_support: float = 0.0
    round_debuff: float = 0.0
    round_combo_hits: int = 0

    # Chat-XP Anti-Spam
    last_chat_ts: float = -1e9
    chat_window_start: float = 0.0
    chat_xp_in_window: int = 0
    last_message: str = ""

    def reset_round(self) -> None:
        self.round_damage = 0.0
        self.round_support = 0.0
        self.round_debuff = 0.0
        self.round_combo_hits = 0

    @property
    def power(self) -> float:
        """Beitrag zur Roster-Kampfkraft (fuer Boss-Skalierung)."""
        return float(self.level)


@dataclass
class LevelUp:
    player: RuntimePlayer
    old_level: int
    new_level: int
    unlocked_slots: list[str]


class PlayerRegistry:
    def __init__(self, balance: BalanceConfig, classes: dict[str, ClassDef] | None = None):
        self.balance = balance
        self.classes = classes or load_class_defs()
        self._class_ids = list(self.classes.keys())
        self.players: dict[str, RuntimePlayer] = {}
        self.class_counts: Counter[str] = Counter()

    # --- Klassenvergabe -------------------------------------------------------

    def _assign_class(self, user_id: str) -> str:
        """Deterministisch aus dem User-ID-Hash, mit Live-Balancing-Soft-Cap."""
        primary = self._class_ids[_stable_hash(user_id) % len(self._class_ids)]
        total = sum(self.class_counts.values()) + 1
        if self.class_counts[primary] / total <= self.balance.class_soft_cap:
            return primary
        # Ueberrepraesentiert -> in die am schwaechsten besetzte Klasse umleiten.
        return min(self._class_ids, key=lambda c: (self.class_counts[c], c))

    def get_or_create(self, user_id: str, username: str) -> tuple[RuntimePlayer, bool]:
        player = self.players.get(user_id)
        if player is not None:
            player.username = username
            player.present = True
            return player, False

        class_id = self._assign_class(user_id)
        player = RuntimePlayer(user_id=user_id, username=username, class_id=class_id)
        player.stats = derive_stats(self.classes[class_id], player.level)
        self.players[user_id] = player
        self.class_counts[class_id] += 1
        return player, True

    # --- XP / Level -----------------------------------------------------------

    def add_xp(self, player: RuntimePlayer, amount: int) -> list[LevelUp]:
        if amount <= 0:
            return []
        player.xp += amount
        levelups: list[LevelUp] = []
        while player.xp >= xp_to_next(player.level, self.balance):
            player.xp -= xp_to_next(player.level, self.balance)
            old = player.level
            player.level += 1
            player.stats = derive_stats(self.classes[player.class_id], player.level)
            levelups.append(LevelUp(player, old, player.level,
                                    newly_unlocked(old, player.level)))
        return levelups

    def award_chat_xp(self, player: RuntimePlayer, now: float, message: str) -> int:
        """XP fuer eine Chat-Nachricht mit Anti-Spam (Cooldown, Cap, Dedupe)."""
        b = self.balance
        if now - player.last_chat_ts < b.xp_chat_cooldown_sec:
            return 0
        if message and message == player.last_message:
            player.last_message = message
            player.last_chat_ts = now
            return 0
        player.last_message = message
        player.last_chat_ts = now

        if now - player.chat_window_start >= 60.0:
            player.chat_window_start = now
            player.chat_xp_in_window = 0
        remaining_cap = b.xp_chat_max_per_min - player.chat_xp_in_window
        if remaining_cap <= 0:
            return 0
        amount = min(b.xp_chat_per_message, remaining_cap)
        player.chat_xp_in_window += amount
        return amount

    # --- Roster-Hilfen --------------------------------------------------------

    def present_players(self) -> list[RuntimePlayer]:
        return [p for p in self.players.values() if p.present]

    def active_power(self) -> float:
        return sum(p.power for p in self.present_players())
