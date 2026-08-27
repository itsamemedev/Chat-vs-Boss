"""Audit-Logger: schreibt jedes Event strukturiert ins Log.

Demonstriert die lose Kopplung: dieser Logger abonniert die Basisklasse `Event`
und bekommt dadurch ALLE Events, ohne dass irgendein Subsystem ihn kennt.
"""

from __future__ import annotations

import logging
from dataclasses import asdict

from app.eventbus import EventBus
from app.events import Event
from app.logging_config import kv


class AuditLogger:
    def __init__(self, bus: EventBus, logger: logging.Logger | None = None) -> None:
        self._log = logger or logging.getLogger("audit")
        bus.subscribe(Event, self._on_event)

    def _on_event(self, event: Event) -> None:
        fields = {k: v for k, v in asdict(event).items() if k != "timestamp"}
        self._log.info("%s %s", event.name, kv(**fields))
