"""Seed-Daten: Referenzdaten, die dem Spiel-Design gehoeren.

Eine Quelle der Wahrheit:
* Klassen  -> game.defaults.CLASSES
* Settings -> game.defaults.settings_rows()  (aus der Engine-BalanceConfig abgeleitet)

Idempotent — mehrfacher Aufruf fuegt nichts doppelt ein. Gifts werden NICHT
geseedet (brauchen echte TikTok-Gift-IDs, ab Phase 5).
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import CharacterClass, Setting
from game.defaults import CLASSES, settings_rows


def seed_defaults(session: Session) -> None:
    """Fuegt fehlende Klassen und Settings ein. Bestehende bleiben unveraendert."""
    existing_classes = {c.id for c in session.query(CharacterClass.id).all()}
    for data in CLASSES:
        if data["id"] not in existing_classes:
            session.add(CharacterClass(**data))

    existing_settings = {s.key for s in session.query(Setting.key).all()}
    for data in settings_rows():
        if data["key"] not in existing_settings:
            session.add(Setting(
                key=data["key"], value=data["value"],
                description=data.get("description", "")))

    session.flush()
