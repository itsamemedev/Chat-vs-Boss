"""EventSource — pluggbare Quelle interner Events.

Die Engine konsumiert Events ausschliesslich vom Bus und weiss NICHT, woher sie
kommen. Dadurch sind Quellen austauschbar:
* `TikTokListener`      — echte Live-Events (tiktok/listener.py)
* `ScriptedEventSource` — feste Event-Liste (God-Mode, Tests, Replays)
* die Simulation (game/simulation.py) publiziert ebenfalls direkt auf den Bus.

Ein Quellenwechsel beruehrt die Engine nie.
"""

from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable, Iterable

from app.eventbus import EventBus
from app.events import Event


class EventSource(ABC):
    @abstractmethod
    async def run(self) -> None:
        """Produziert Events auf den Bus, bis gestoppt."""

    def stop(self) -> None:
        """Signalisiert das Beenden (Default: no-op)."""


class ScriptedEventSource(EventSource):
    """Publiziert eine feste/erzeugte Event-Sequenz (God-Mode, Tests)."""

    def __init__(self, bus: EventBus, events: Iterable[Event], *,
                 delay: float = 0.0,
                 sleep: Callable[[float], Awaitable[None]] = asyncio.sleep) -> None:
        self.bus = bus
        self._events = list(events)
        self._delay = delay
        self._sleep = sleep
        self._stopped = False

    def stop(self) -> None:
        self._stopped = True

    async def run(self) -> None:
        for event in self._events:
            if self._stopped:
                break
            await self.bus.publish(event)
            if self._delay:
                await self._sleep(self._delay)
