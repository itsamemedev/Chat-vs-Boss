"""Tests fuer die TikTok-Event-Uebersetzung.

Teil 1: duck-typed mit SimpleNamespace (dependency-frei).
Teil 2: gegen die ECHTEN TikTokLive-Objekte, falls installiert (skip sonst).
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.events import ChatMessageEvent, GiftReceivedEvent
from tiktok.events import map_comment, map_follow, map_gift, map_join, map_like


def _user(uid=123, handle="kevin", nick="Kevin"):
    return SimpleNamespace(id=uid, unique_id=handle, nickname=nick)


def test_map_comment():
    raw = SimpleNamespace(user=_user(), comment="los gehts")
    ev = map_comment(raw)
    assert isinstance(ev, ChatMessageEvent)
    assert ev.user_id == "123"
    assert ev.username == "Kevin"
    assert ev.text == "los gehts"


def test_map_comment_without_user_is_none():
    assert map_comment(SimpleNamespace(user=None, comment="x")) is None


def test_map_gift_streak_end_counts():
    gift = SimpleNamespace(id=5655, name="Rose", diamond_count=1, streakable=True)
    raw = SimpleNamespace(user=_user(), gift=gift, repeat_count=7, streaking=False)
    ev = map_gift(raw)
    assert isinstance(ev, GiftReceivedEvent)
    assert ev.gift_id == 5655
    assert ev.coin_value == 1
    assert ev.repeat_count == 7


def test_map_gift_while_streaking_is_none():
    gift = SimpleNamespace(id=5655, name="Rose", diamond_count=1, streakable=True)
    raw = SimpleNamespace(user=_user(), gift=gift, repeat_count=3, streaking=True)
    assert map_gift(raw) is None


def test_map_gift_missing_fields_defaults():
    # Kaputtes/leeres Gift -> defensive Defaults, kein Crash.
    raw = SimpleNamespace(user=_user(), gift=SimpleNamespace(), streaking=False)
    ev = map_gift(raw)
    assert ev.gift_id == 0
    assert ev.coin_value == 0
    assert ev.repeat_count == 1


def test_map_like_and_follow_and_join():
    assert map_like(SimpleNamespace(user=_user(), count=5)).count == 5
    assert map_follow(SimpleNamespace(user=_user())).user_id == "123"
    assert map_join(SimpleNamespace(user=_user())).username == "Kevin"


def test_fallback_to_handle_when_no_numeric_id():
    raw = SimpleNamespace(user=SimpleNamespace(id=0, unique_id="anna", nickname=""),
                          comment="hi")
    ev = map_comment(raw)
    assert ev.user_id == "anna"     # faellt auf @handle zurueck
    assert ev.username == "anna"


# --- Teil 2: echte TikTokLive-Objekte -----------------------------------------

tiktoklive = pytest.importorskip("TikTokLive")


def test_map_against_real_extended_user_and_gift():
    from TikTokLive.proto.custom_proto import ExtendedGift, ExtendedUser

    user = ExtendedUser()
    user.id = 700000000000000000
    gift = ExtendedGift()
    gift.id = 5655
    gift.diamond_count = 1

    raw = SimpleNamespace(user=user, gift=gift, repeat_count=2, streaking=False)
    ev = map_gift(raw)
    assert ev.user_id == "700000000000000000"
    assert ev.gift_id == 5655
    assert ev.coin_value == 1
    assert ev.repeat_count == 2
