"""ORM-Modelle (SQLAlchemy 2.0).

Konventionen fuer MariaDB-Kompatibilitaet:
* Reservierte Woerter vermieden: Spalte `defense` statt `def`, `event_type`/
  `ability_type` statt `type`.
* Alle indizierten/unique String-Spalten haben eine explizite Laenge
  (MariaDB verlangt das; SQLite ignoriert Laengen).
* JSON via `sqlalchemy.JSON` -> nativer JSON-Typ auf MariaDB, TEXT+Serialisierung
  auf SQLite.
* TikTok-User-IDs als String (koennen 64-Bit-BIGINT sprengen).
* MariaDB-Charset: Datenbank mit `utf8mb4` anlegen (siehe README/.env.example).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base, utcnow


# =============================================================================
# Referenz-/Design-Daten
# =============================================================================

class CharacterClass(Base):
    """Klassendefinition (config-getrieben, ergaenzbar ohne Code-Aenderung)."""

    __tablename__ = "classes"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)  # "warrior", ...
    name: Mapped[str] = mapped_column(String(64))
    role: Mapped[str] = mapped_column(String(32))
    base_stats: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    growth: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    signature_debuff: Mapped[str | None] = mapped_column(String(32), nullable=True)

    players: Mapped[list["Player"]] = relationship(back_populates="character_class")


class Skill(Base):
    """Skill-Definition, klassengebunden."""

    __tablename__ = "skills"

    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    class_id: Mapped[str] = mapped_column(ForeignKey("classes.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(64))
    unlock_level: Mapped[int] = mapped_column(Integer, default=1)
    skill_kind: Mapped[str] = mapped_column(String(32), default="skill")  # basic|skill|ultimate
    params: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class StatusEffect(Base):
    """Einheitliche Definition fuer Buffs, Debuffs und Team-Buffs."""

    __tablename__ = "status_effects"

    id: Mapped[str] = mapped_column(String(48), primary_key=True)  # "burn", "enrage", ...
    name: Mapped[str] = mapped_column(String(64))
    kind: Mapped[str] = mapped_column(String(16))  # buff | debuff
    modifiers: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    dot: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    stacking_policy: Mapped[str] = mapped_column(String(24), default="none")
    max_stacks: Mapped[int] = mapped_column(Integer, default=1)
    duration: Mapped[float] = mapped_column(Float, default=0.0)
    tick_interval: Mapped[float | None] = mapped_column(Float, nullable=True)


class Achievement(Base):
    __tablename__ = "achievements"

    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    name: Mapped[str] = mapped_column(String(96))
    description: Mapped[str] = mapped_column(String(255), default="")


class Setting(Base):
    """Live-tunebare Spiel-/Balancing-Werte (key -> JSON)."""

    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[Any] = mapped_column(JSON)
    description: Mapped[str] = mapped_column(String(255), default="")


class Gift(Base):
    """Gift-Konfiguration — komplett DB-getrieben (nichts hartkodiert)."""

    __tablename__ = "gifts"

    id: Mapped[int] = mapped_column(primary_key=True)
    tiktok_gift_id: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(96))
    coin_value: Mapped[int] = mapped_column(Integer, default=0)
    category: Mapped[str] = mapped_column(String(32), default="")
    action_type: Mapped[str] = mapped_column(String(32), default="attack")
    damage: Mapped[int] = mapped_column(Integer, default=0)
    xp: Mapped[int] = mapped_column(Integer, default=0)
    energy: Mapped[int] = mapped_column(Integer, default=0)
    buff_id: Mapped[str | None] = mapped_column(
        ForeignKey("status_effects.id", ondelete="SET NULL"), nullable=True)
    debuff_id: Mapped[str | None] = mapped_column(
        ForeignKey("status_effects.id", ondelete="SET NULL"), nullable=True)
    skill_id: Mapped[str | None] = mapped_column(
        ForeignKey("skills.id", ondelete="SET NULL"), nullable=True)
    cooldown: Mapped[float] = mapped_column(Float, default=0.0)
    multiplier: Mapped[float] = mapped_column(Float, default=1.0)
    animation: Mapped[str | None] = mapped_column(String(96), nullable=True)
    sound: Mapped[str | None] = mapped_column(String(96), nullable=True)


# =============================================================================
# Boss
# =============================================================================

class Boss(Base):
    """Boss-Template."""

    __tablename__ = "bosses"

    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    name: Mapped[str] = mapped_column(String(96))
    tier: Mapped[int] = mapped_column(Integer, default=2)  # 1=mini 2=standard 3=elite
    base_stats: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    ability_set: Mapped[list[Any]] = mapped_column(JSON, default=list)  # geordnete ability-ids
    sprite_set: Mapped[str] = mapped_column(String(64), default="")

    abilities: Mapped[list["BossAbility"]] = relationship(
        back_populates="boss", cascade="all, delete-orphan")
    instances: Mapped[list["BossInstance"]] = relationship(back_populates="boss")


class BossAbility(Base):
    __tablename__ = "boss_abilities"

    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    boss_id: Mapped[str] = mapped_column(ForeignKey("bosses.id", ondelete="CASCADE"))
    ability_type: Mapped[str] = mapped_column(String(32))
    params: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    cooldown: Mapped[float] = mapped_column(Float, default=0.0)

    boss: Mapped["Boss"] = relationship(back_populates="abilities")


class BossInstance(Base):
    """Konkreter Boss innerhalb einer Runde (mehrere pro Runde bei Eskalation)."""

    __tablename__ = "boss_instances"

    id: Mapped[int] = mapped_column(primary_key=True)
    round_id: Mapped[int] = mapped_column(
        ForeignKey("rounds.id", ondelete="CASCADE"), index=True)
    boss_id: Mapped[str] = mapped_column(ForeignKey("bosses.id"))
    level: Mapped[int] = mapped_column(Integer, default=1)
    hp_max: Mapped[int] = mapped_column(BigInteger, default=0)
    hp_current: Mapped[int] = mapped_column(BigInteger, default=0)
    phase: Mapped[str] = mapped_column(String(32), default="spawn")
    state: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)

    round: Mapped["Round"] = relationship(back_populates="boss_instances")
    boss: Mapped["Boss"] = relationship(back_populates="instances")


# =============================================================================
# Runde
# =============================================================================

class Round(Base):
    __tablename__ = "rounds"

    id: Mapped[int] = mapped_column(primary_key=True)
    started_at: Mapped[datetime] = mapped_column(default=utcnow)
    ended_at: Mapped[datetime | None] = mapped_column(nullable=True)
    result: Mapped[str | None] = mapped_column(String(16), nullable=True)  # win|loss|None
    mvp_player_id: Mapped[int | None] = mapped_column(
        ForeignKey("players.id", ondelete="SET NULL"), nullable=True)

    boss_instances: Mapped[list["BossInstance"]] = relationship(
        back_populates="round", cascade="all, delete-orphan")
    events: Mapped[list["RoundEvent"]] = relationship(
        back_populates="round", cascade="all, delete-orphan")


class RoundEvent(Base):
    __tablename__ = "round_events"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    round_id: Mapped[int] = mapped_column(
        ForeignKey("rounds.id", ondelete="CASCADE"), index=True)
    event_type: Mapped[str] = mapped_column(String(48))
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    ts: Mapped[datetime] = mapped_column(default=utcnow, index=True)

    round: Mapped["Round"] = relationship(back_populates="events")


# =============================================================================
# Spieler + persistente Progression
# =============================================================================

class Player(Base):
    __tablename__ = "players"

    id: Mapped[int] = mapped_column(primary_key=True)  # interner PK
    tiktok_user_id: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    unique_id: Mapped[str] = mapped_column(String(64), index=True)  # @name (aenderbar)
    nickname: Mapped[str] = mapped_column(String(128), default="")
    class_id: Mapped[str] = mapped_column(ForeignKey("classes.id"))
    level: Mapped[int] = mapped_column(Integer, default=1)
    xp: Mapped[int] = mapped_column(BigInteger, default=0)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    last_seen: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)

    character_class: Mapped["CharacterClass"] = relationship(back_populates="players")
    stats: Mapped["PlayerStats"] = relationship(
        back_populates="player", cascade="all, delete-orphan", uselist=False)
    progression: Mapped["PlayerProgression"] = relationship(
        back_populates="player", cascade="all, delete-orphan", uselist=False)
    skills: Mapped[list["PlayerSkill"]] = relationship(
        back_populates="player", cascade="all, delete-orphan")
    events: Mapped[list["PlayerEvent"]] = relationship(
        back_populates="player", cascade="all, delete-orphan")
    achievements: Mapped[list["PlayerAchievement"]] = relationship(
        back_populates="player", cascade="all, delete-orphan")


class PlayerStats(Base):
    """Aktueller berechneter Stat-Snapshot (aus Klasse + Level abgeleitet)."""

    __tablename__ = "player_stats"

    player_id: Mapped[int] = mapped_column(
        ForeignKey("players.id", ondelete="CASCADE"), primary_key=True)
    hp_max: Mapped[int] = mapped_column(Integer, default=0)
    atk: Mapped[int] = mapped_column(Integer, default=0)
    defense: Mapped[int] = mapped_column(Integer, default=0)  # 'def' ist reserviert
    spd: Mapped[int] = mapped_column(Integer, default=0)
    crit_chance: Mapped[float] = mapped_column(Float, default=0.0)
    crit_dmg: Mapped[float] = mapped_column(Float, default=1.5)
    energy: Mapped[int] = mapped_column(Integer, default=0)
    magic: Mapped[int] = mapped_column(Integer, default=0)

    player: Mapped["Player"] = relationship(back_populates="stats")


class PlayerProgression(Base):
    """Lifetime-Aggregate ueber alle Runden."""

    __tablename__ = "player_progression"

    player_id: Mapped[int] = mapped_column(
        ForeignKey("players.id", ondelete="CASCADE"), primary_key=True)
    total_damage: Mapped[int] = mapped_column(BigInteger, default=0)
    wins: Mapped[int] = mapped_column(Integer, default=0)
    mvps: Mapped[int] = mapped_column(Integer, default=0)
    rounds_played: Mapped[int] = mapped_column(Integer, default=0)
    top_support_count: Mapped[int] = mapped_column(Integer, default=0)
    top_debuffer_count: Mapped[int] = mapped_column(Integer, default=0)
    top_combo_count: Mapped[int] = mapped_column(Integer, default=0)

    player: Mapped["Player"] = relationship(back_populates="progression")


class PlayerSkill(Base):
    __tablename__ = "player_skills"
    __table_args__ = (UniqueConstraint("player_id", "skill_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    player_id: Mapped[int] = mapped_column(
        ForeignKey("players.id", ondelete="CASCADE"), index=True)
    skill_id: Mapped[str] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"))
    unlocked_at_level: Mapped[int] = mapped_column(Integer, default=1)

    player: Mapped["Player"] = relationship(back_populates="skills")


class PlayerEvent(Base):
    """Audit-/XP-Historie pro Spieler."""

    __tablename__ = "player_events"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    player_id: Mapped[int] = mapped_column(
        ForeignKey("players.id", ondelete="CASCADE"), index=True)
    event_type: Mapped[str] = mapped_column(String(48))
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    ts: Mapped[datetime] = mapped_column(default=utcnow, index=True)

    player: Mapped["Player"] = relationship(back_populates="events")


class PlayerAchievement(Base):
    __tablename__ = "player_achievements"
    __table_args__ = (UniqueConstraint("player_id", "achievement_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    player_id: Mapped[int] = mapped_column(
        ForeignKey("players.id", ondelete="CASCADE"), index=True)
    achievement_id: Mapped[str] = mapped_column(
        ForeignKey("achievements.id", ondelete="CASCADE"))
    unlocked_at: Mapped[datetime] = mapped_column(default=utcnow)

    player: Mapped["Player"] = relationship(back_populates="achievements")


class GiftEvent(Base):
    __tablename__ = "gift_events"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    round_id: Mapped[int | None] = mapped_column(
        ForeignKey("rounds.id", ondelete="SET NULL"), nullable=True, index=True)
    player_id: Mapped[int] = mapped_column(
        ForeignKey("players.id", ondelete="CASCADE"), index=True)
    gift_id: Mapped[int] = mapped_column(ForeignKey("gifts.id", ondelete="CASCADE"))
    repeat_count: Mapped[int] = mapped_column(Integer, default=1)
    ts: Mapped[datetime] = mapped_column(default=utcnow, index=True)
