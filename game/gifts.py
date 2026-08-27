"""Gift -> Gameplay-Aktion.

Zwei Ebenen:
* **Tier-Regeln** nach Coin-Wert (Fallback) -> auch unbekannte / kuenftige Gifts
  tun etwas Sinnvolles. Kein hartkodiertes Gift noetig.
* **Overrides** pro `tiktok_gift_id` (aus der DB, Phase 5/6) -> spezifische Gifts
  koennen abweichen.

Wert -> AKTION, nicht Wert -> Schaden 1:1. Der Schaden ist gedaempft
(base * value^exp, gedeckelt), damit "wer am meisten zahlt, gewinnt" gebrochen
wird und kostenlose Zuschauer ueber Chat/Combo relevant bleiben.
"""

from __future__ import annotations

from dataclasses import dataclass

from game.balance import BalanceConfig

# Aktionstypen
ATTACK_ACTIONS = frozenset({"attack", "strike", "ultimate"})


@dataclass(frozen=True)
class GiftTier:
    min_coin: int
    action_type: str
    debuff_id: str | None = None
    team_buff_id: str | None = None
    energy: int = 0
    xp: int = 0


@dataclass(frozen=True)
class ResolvedGift:
    action_type: str
    damage: float
    energy: int
    xp: int
    debuff_id: str | None
    team_buff_id: str | None


# Coin-Wert -> Tier (Vorschlag; deckt sich mit GDD Abschnitt 13)
DEFAULT_TIERS: tuple[GiftTier, ...] = (
    GiftTier(0, "energy", energy=3, xp=1),                                  # Rose & Kleinst
    GiftTier(2, "attack", xp=2),                                            # normales Gift
    GiftTier(11, "strike", debuff_id="vulnerability", xp=4),                # seltenes Gift
    GiftTier(100, "team_buff", team_buff_id="team_berserker", xp=10),       # grosses Gift
    GiftTier(1000, "ultimate", team_buff_id="team_inferno", xp=25),         # sehr grosses Gift
)


class GiftCatalog:
    def __init__(self, balance: BalanceConfig,
                 tiers: tuple[GiftTier, ...] = DEFAULT_TIERS,
                 overrides: dict[int, GiftTier] | None = None) -> None:
        self.balance = balance
        self.tiers = tuple(sorted(tiers, key=lambda t: t.min_coin))
        self.overrides = overrides or {}

    def _tier_for(self, coin_value: int) -> GiftTier:
        chosen = self.tiers[0]
        for tier in self.tiers:
            if coin_value >= tier.min_coin:
                chosen = tier
        return chosen

    def _damage(self, total_value: int) -> float:
        b = self.balance
        raw = b.gift_damage_base * (total_value ** b.gift_damage_exp)
        return min(b.gift_damage_cap, raw)

    def resolve(self, gift_id: int, coin_value: int, repeat_count: int = 1) -> ResolvedGift:
        coin_value = max(0, coin_value)
        repeat = max(1, repeat_count)
        total_value = max(1, coin_value) * repeat

        tier = self.overrides.get(gift_id) or self._tier_for(coin_value)
        damage = self._damage(total_value) if tier.action_type in ATTACK_ACTIONS else 0.0
        return ResolvedGift(
            action_type=tier.action_type,
            damage=damage,
            energy=tier.energy * repeat,
            xp=tier.xp,
            debuff_id=tier.debuff_id,
            team_buff_id=tier.team_buff_id,
        )

    @classmethod
    def from_db(cls, session, balance: BalanceConfig) -> "GiftCatalog":
        """Laedt spezifische Gift-Overrides aus der `gifts`-Tabelle."""
        from app.models import Gift
        overrides: dict[int, GiftTier] = {}
        for g in session.query(Gift).all():
            overrides[g.tiktok_gift_id] = GiftTier(
                min_coin=g.coin_value, action_type=g.action_type,
                debuff_id=g.debuff_id, team_buff_id=g.buff_id,
                energy=g.energy, xp=g.xp)
        return cls(balance, overrides=overrides)
