"""Uebersetzung TikTokLive-Events -> interne kanonische Events.

Bewusst **duck-typed** (nur `getattr`) und ohne TikTokLive-Import:
* netzwerk- und dependency-frei testbar,
* robust gegen Versionsunterschiede — fehlt ein Feld, wird defensiv defaulted,
  ein einzelnes kaputtes Event fuehrt nie zum Absturz (Aufrufer isoliert zusaetzlich).

Zielstruktur (TikTokLive 7.x, per Introspektion verifiziert):
* user.id (numerisch, stabil), user.unique_id (@handle), user.nickname
* gift.id, gift.diamond_count (Coin-Wert), gift.streakable, gift.name
* GiftEvent.repeat_count, GiftEvent.streaking (Streak laeuft noch)
"""

from __future__ import annotations

from app.events import (
    ChatMessageEvent,
    Event,
    FollowEvent,
    GiftReceivedEvent,
    LikeEvent,
    PlayerJoinedEvent,
)


def _identity(user: object) -> tuple[str, str] | None:
    """(user_id, username) aus einem TikTokLive-User; None wenn unbrauchbar."""
    if user is None:
        return None
    raw_id = getattr(user, "id", None)
    handle = getattr(user, "unique_id", None) or ""
    user_id = str(raw_id) if raw_id else handle
    if not user_id:
        return None
    username = (getattr(user, "nickname", None) or getattr(user, "nick_name", None)
                or handle or user_id)
    return user_id, username


def map_comment(raw: object) -> ChatMessageEvent | None:
    ident = _identity(getattr(raw, "user", None))
    if ident is None:
        return None
    text = getattr(raw, "comment", None) or ""
    return ChatMessageEvent(user_id=ident[0], username=ident[1], text=text)


def map_gift(raw: object) -> GiftReceivedEvent | None:
    # Streakable Gifts nur beim Streak-ENDE zaehlen (sonst Mehrfachzaehlung).
    if getattr(raw, "streaking", False):
        return None
    ident = _identity(getattr(raw, "user", None))
    if ident is None:
        return None
    gift = getattr(raw, "gift", None)
    gift_id = int(getattr(gift, "id", 0) or 0)
    gift_name = getattr(gift, "name", None) or getattr(gift, "gift_name", None) or ""
    coin_value = int(getattr(gift, "diamond_count", 0) or 0)
    repeat = int(getattr(raw, "repeat_count", 1) or 1)
    return GiftReceivedEvent(
        user_id=ident[0], username=ident[1], gift_id=gift_id, gift_name=gift_name,
        repeat_count=max(1, repeat), coin_value=max(0, coin_value))


def map_like(raw: object) -> LikeEvent | None:
    ident = _identity(getattr(raw, "user", None))
    if ident is None:
        return None
    count = int(getattr(raw, "count", 1) or 1)
    return LikeEvent(user_id=ident[0], username=ident[1], count=max(1, count))


def map_follow(raw: object) -> FollowEvent | None:
    ident = _identity(getattr(raw, "user", None))
    if ident is None:
        return None
    return FollowEvent(user_id=ident[0], username=ident[1])


def map_join(raw: object) -> PlayerJoinedEvent | None:
    ident = _identity(getattr(raw, "user", None))
    if ident is None:
        return None
    return PlayerJoinedEvent(user_id=ident[0], username=ident[1])


# Name -> Mapper (vom Listener genutzt)
MAPPERS: dict[str, object] = {
    "comment": map_comment,
    "gift": map_gift,
    "like": map_like,
    "follow": map_follow,
    "join": map_join,
}
