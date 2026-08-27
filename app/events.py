"""Interne Domain-Events.

Alle Events sind unveraenderliche (frozen) Dataclasses und werden mit
Keyword-Argumenten konstruiert (`kw_only=True`), damit Vererbung ohne
Feld-Reihenfolgen-Probleme funktioniert und die Konstruktion selbsterklaerend
bleibt:

    ChatMessageEvent(user_id="7x…", username="kevin", text="los")

Diese Events sind das gemeinsame Vokabular zwischen Listener, Engine, Renderer
und Dashboard. Kein Subsystem kennt die Interna eines anderen — sie tauschen nur
Events ueber den EventBus aus.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


def _now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True, kw_only=True)
class Event:
    """Basisklasse aller Events. Traegt den Erstellungszeitpunkt (UTC)."""

    timestamp: datetime = field(default_factory=_now)

    @property
    def name(self) -> str:
        return type(self).__name__


# --- Zuschauer / Chat ---------------------------------------------------------

@dataclass(frozen=True, kw_only=True)
class PlayerJoinedEvent(Event):
    user_id: str
    username: str


@dataclass(frozen=True, kw_only=True)
class ChatMessageEvent(Event):
    user_id: str
    username: str
    text: str


@dataclass(frozen=True, kw_only=True)
class FollowEvent(Event):
    user_id: str
    username: str


@dataclass(frozen=True, kw_only=True)
class LikeEvent(Event):
    user_id: str
    username: str
    count: int = 1


@dataclass(frozen=True, kw_only=True)
class GiftReceivedEvent(Event):
    user_id: str
    username: str
    gift_id: int
    gift_name: str
    repeat_count: int = 1
    coin_value: int = 0


# --- Progression --------------------------------------------------------------

@dataclass(frozen=True, kw_only=True)
class PlayerLevelUpEvent(Event):
    user_id: str
    username: str
    new_level: int


# --- Kampf --------------------------------------------------------------------

@dataclass(frozen=True, kw_only=True)
class SkillTriggeredEvent(Event):
    user_id: str
    skill_id: str
    target: str = "boss"


@dataclass(frozen=True, kw_only=True)
class DamageEvent(Event):
    source_user_id: str
    target: str
    amount: int
    is_crit: bool = False


@dataclass(frozen=True, kw_only=True)
class BuffAppliedEvent(Event):
    target: str
    buff_id: str
    duration: float


@dataclass(frozen=True, kw_only=True)
class DebuffAppliedEvent(Event):
    source_user_id: str
    target: str
    debuff_id: str
    duration: float


# --- Boss / Runde -------------------------------------------------------------

@dataclass(frozen=True, kw_only=True)
class BossPhaseChangedEvent(Event):
    round_id: int
    phase: str


@dataclass(frozen=True, kw_only=True)
class BossDefeatedEvent(Event):
    round_id: int
    boss_name: str


@dataclass(frozen=True, kw_only=True)
class RoundStartedEvent(Event):
    round_id: int
    boss_name: str


@dataclass(frozen=True, kw_only=True)
class RoundEndedEvent(Event):
    round_id: int
    result: str            # "win" | "loss"
    mvp_username: str | None = None
