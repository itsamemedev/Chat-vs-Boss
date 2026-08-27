"""Tests fuer den Gift-Katalog."""

from __future__ import annotations

from game.balance import BalanceConfig
from game.gifts import GiftCatalog


def cat():
    return GiftCatalog(BalanceConfig())


def test_tiers_by_coin_value():
    c = cat()
    assert c.resolve(1, 1).action_type == "energy"
    assert c.resolve(1, 5).action_type == "attack"
    assert c.resolve(1, 30).action_type == "strike"
    assert c.resolve(1, 300).action_type == "team_buff"
    assert c.resolve(1, 1500).action_type == "ultimate"


def test_strike_applies_debuff():
    r = cat().resolve(1, 30)
    assert r.debuff_id == "vulnerability"
    assert r.damage > 0


def test_big_gift_grants_team_buff_no_damage():
    r = cat().resolve(1, 300)
    assert r.team_buff_id == "team_berserker"
    assert r.damage == 0.0


def test_damage_is_damped_sublinear():
    c = cat()
    # 100x Coin-Wert darf nicht 100x Schaden ergeben (Exponent 0.7).
    d_low = c.resolve(1, 10).damage
    d_high = c.resolve(1, 1000).damage  # ultimate, aber Schadensformel gleich
    assert d_high < 100 * d_low


def test_damage_cap():
    c = cat()
    huge = c.resolve(1, 10_000_000).damage
    assert huge == BalanceConfig().gift_damage_cap


def test_repeat_count_scales_value():
    c = cat()
    single = c.resolve(1, 5, repeat_count=1).damage
    many = c.resolve(1, 5, repeat_count=10).damage
    assert many > single


def test_energy_scales_with_repeat():
    r = cat().resolve(1, 1, repeat_count=5)
    assert r.energy == 3 * 5


def test_from_db_override(session):
    from app.seed import seed_defaults
    seed_defaults(session)
    session.commit()
    catalog = GiftCatalog.from_db(session, BalanceConfig())
    # Platzhalter-Gift 900030 -> strike + vulnerability
    r = catalog.resolve(900030, coin_value=30)
    assert r.action_type == "strike"
    assert r.debuff_id == "vulnerability"
    # Unbekannte Gift-ID faellt auf Tier-Regeln zurueck
    assert catalog.resolve(999999, coin_value=1).action_type == "energy"
