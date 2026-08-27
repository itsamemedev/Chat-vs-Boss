"""Interner asynchroner Event-Bus (Publish/Subscribe).

Entwurfsziele:

* **Lose Kopplung** — Subsysteme kommunizieren nur ueber Events.
* **Exception-Isolation** — ein fehlerhafter Handler darf niemals den Bus oder
  andere Handler zum Absturz bringen (zentrale Anforderung: ein einzelnes
  fehlerhaftes TikTok-Event darf das Spiel nicht crashen).
* **Subklassen-Dispatch** — wer `Event` (die Basisklasse) abonniert, erhaelt
  ALLE Events. Nuetzlich fuer Audit-Logging und Persistenz.
* **Sync + Async Handler** — beides wird unterstuetzt.

Handler werden pro Event-Typ sequenziell in Registrierungsreihenfolge
aufgerufen (deterministisch — wichtig fuer die Game-Logik).
"""

from __future__ import annotations

import inspect
import logging
from collections import defaultdict
from typing import Awaitable, Callable, TypeVar

from app.events import Event
from app.logging_config import kv

E = TypeVar("E", bound=Event)
Handler = Callable[[Event], "Awaitable[None] | None"]


class EventBus:
    def __init__(self, logger: logging.Logger | None = None) -> None:
        self._handlers: dict[type[Event], list[Handler]] = defaultdict(list)
        self._log = logger or logging.getLogger("eventbus")

    def subscribe(self, event_type: type[E], handler: Callable[[E], "Awaitable[None] | None"]) -> None:
        """Registriert `handler` fuer `event_type` (inkl. dessen Subklassen)."""
        self._handlers[event_type].append(handler)  # type: ignore[arg-type]
        self._log.debug("subscribe %s", kv(event=event_type.__name__,
                                           handler=getattr(handler, "__name__", repr(handler))))

    def unsubscribe(self, event_type: type[E], handler: Callable[[E], "Awaitable[None] | None"]) -> None:
        handlers = self._handlers.get(event_type)
        if handlers and handler in handlers:
            handlers.remove(handler)  # type: ignore[arg-type]

    def handler_count(self, event_type: type[Event]) -> int:
        return len(self._handlers.get(event_type, ()))

    async def publish(self, event: Event) -> None:
        """Stellt `event` an alle passenden Handler zu (Basisklassen inklusive)."""
        # __mro__ enthaelt die Klasse selbst, alle Basisklassen und `object`.
        # So erhalten sowohl exakte Abonnenten als auch Event-Basis-Abonnenten
        # das Event.
        for klass in type(event).__mro__:
            handlers = self._handlers.get(klass)
            if not handlers:
                continue
            # Kopie, damit (Un-)Subscribe innerhalb eines Handlers sicher ist.
            for handler in list(handlers):
                await self._dispatch(handler, event)

    async def _dispatch(self, handler: Handler, event: Event) -> None:
        try:
            result = handler(event)
            if inspect.isawaitable(result):
                await result
        except Exception:  # noqa: BLE001 — bewusst breit: Bus muss robust bleiben.
            self._log.exception(
                "handler_error %s",
                kv(event=event.name,
                   handler=getattr(handler, "__name__", repr(handler))),
            )
