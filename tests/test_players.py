"""Tests fuer Spieler-Registry: Klassenvergabe, XP/Level, Chat-Anti-Spam."""

from __future__ import annotations

from collections import Counter

from game.balance import BalanceConfig
from game.players import PlayerRegistry, xp_to_next


def test_xp_curve_monotonic():
    b = BalanceConfig()
    assert xp_to_next(1, b) < xp_to_next(10, b) < xp_to_next(50, b)


def test_class_assignment_deterministic_same_user():
    b = BalanceConfig()
    r1 = PlayerRegistry(b)
    r2 = PlayerRegistry(b)
    p1, _ = r1.get_or_create("user_42", "a")
    p2, _ = r2.get_or_create("user_42", "a")
    assert p1.class_id == p2.class_id


def test_get_or_create_idempotent():
    r = PlayerRegistry(BalanceConfig())
    p1, created1 = r.get_or_create("u1", "a")
    p2, created2 = r.get_or_create("u1", "a")
    assert created1 is True and created2 is False
    assert p1 is p2


def test_soft_cap_respected_over_many_users():
    b = BalanceConfig()
    r = PlayerRegistry(b)
    for i in range(600):
        r.get_or_create(f"user_{i}", f"n{i}")
    counts = Counter(p.class_id for p in r.players.values())
    total = sum(counts.values())
    # Keine Klasse deutlich ueber dem Soft-Cap (+ kleiner Puffer).
    for cid, n in counts.items():
        assert n / total <= b.class_soft_cap + 0.05, (cid, n / total)


def test_add_xp_single_levelup():
    b = BalanceConfig()
    r = PlayerRegistry(b)
    p, _ = r.get_or_create("u1", "a")
    need = xp_to_next(1, b)
    ups = r.add_xp(p, need)
    assert p.level == 2
    assert len(ups) == 1
    assert "basic_attack" not in ups[0].unlocked_slots  # bereits auf Lvl1
    assert p.stats.hp_max > 0


def test_add_xp_multi_levelup_and_unlocks():
    b = BalanceConfig()
    r = PlayerRegistry(b)
    p, _ = r.get_or_create("u1", "a")
    ups = r.add_xp(p, 100_000)  # viele Level auf einmal
    assert p.level > 3
    all_unlocked = [s for up in ups for s in up.unlocked_slots]
    assert "skill_1" in all_unlocked  # Level 3


def test_chat_xp_cooldown():
    b = BalanceConfig()
    r = PlayerRegistry(b)
    p, _ = r.get_or_create("u1", "a")
    x1 = r.award_chat_xp(p, now=0.0, message="hi")
    x2 = r.award_chat_xp(p, now=1.0, message="ho")   # innerhalb Cooldown
    assert x1 == b.xp_chat_per_message
    assert x2 == 0


def test_chat_xp_dedupe_identical():
    b = BalanceConfig()
    r = PlayerRegistry(b)
    p, _ = r.get_or_create("u1", "a")
    r.award_chat_xp(p, now=0.0, message="spam")
    x = r.award_chat_xp(p, now=100.0, message="spam")  # identisch -> 0
    assert x == 0


def test_chat_xp_minute_cap():
    b = BalanceConfig()
    r = PlayerRegistry(b)
    p, _ = r.get_or_create("u1", "a")
    total = 0
    now = 0.0
    # Innerhalb EINES 60s-Fensters hart am Cap testen (Cooldown respektieren).
    for i in range(50):
        if now >= 60.0:
            break
        total += r.award_chat_xp(p, now=now, message=f"m{i}")
        now += b.xp_chat_cooldown_sec
    assert total <= b.xp_chat_max_per_min
    assert total == b.xp_chat_max_per_min  # 0,8,..,56 -> 8 Nachrichten -> exakt 15
