"""TikTok-Listener: verbindet TikTokLive -> interne Events, mit Reconnect.

Robustheit (GDD Abschnitt 28):
* automatischer Reconnect mit exponentiellem Backoff + Jitter,
* ein einzelnes fehlerhaftes Event bringt weder Mapping noch Bus zum Absturz,
* sauberer Disconnect setzt den Backoff zurueck.

Der TikTokLive-Client wird **lazy** importiert und ist injizierbar
(`client_factory`, `event_classes`) — dadurch laeuft die Test-Suite ohne
TikTokLive und ohne Netzwerk. Der Sign-Key (Euler Stream) wird ueber die
Umgebungsvariable `SIGN_API_KEY` gesetzt (offizieller TikTokLive-Mechanismus).
"""

from __future__ import annotations

import asyncio
import inspect
import logging
import os
import random
from collections.abc import Awaitable, Callable

from app.eventbus import EventBus
from app.events import Event
from app.logging_config import kv
from tiktok.events import MAPPERS
from tiktok.source import EventSource

ClientFactory = Callable[[], object]
SleepFn = Callable[[float], Awaitable[None]]


class TikTokListener(EventSource):
    def __init__(self, bus: EventBus, unique_id: str, *,
                 euler_api_key: str = "",
                 client_factory: ClientFactory | None = None,
                 event_classes: dict[str, object] | None = None,
                 sleep: SleepFn = asyncio.sleep,
                 backoff_base: float = 2.0, backoff_max: float = 60.0,
                 max_reconnects: int | None = None,
                 logger: logging.Logger | None = None) -> None:
        self.bus = bus
        self.unique_id = unique_id
        self.euler_api_key = euler_api_key
        self._client_factory = client_factory
        self._event_classes = event_classes
        self._sleep = sleep
        self.backoff_base = backoff_base
        self.backoff_max = backoff_max
        self.max_reconnects = max_reconnects
        self.log = logger or logging.getLogger("tiktok")
        self._stopped = False
        self._client: object | None = None

    # === EventSource ==========================================================

    def stop(self) -> None:
        self._stopped = True
        client = self._client
        if client is not None:
            disconnect = getattr(client, "disconnect", None)
            if callable(disconnect):
                try:
                    disconnect()
                except Exception:  # noqa: BLE001
                    pass

    async def run(self) -> None:
        attempt = 0
        while not self._stopped:
            client = self._make_client()
            self._client = client
            self._wire(client)
            try:
                await self._connect(client)
                attempt = 0  # sauberer Disconnect -> Backoff zuruecksetzen
                self.log.info("disconnected %s", kv(unique_id=self.unique_id))
            except Exception as exc:  # noqa: BLE001 — Listener muss robust bleiben
                self.log.warning("connect_error %s",
                                 kv(unique_id=self.unique_id, err=type(exc).__name__))
            if self._stopped:
                break
            delay = self._backoff(attempt)
            attempt += 1
            self.log.info("reconnect %s", kv(attempt=attempt, delay=round(delay, 1)))
            await self._sleep(delay)
            if self.max_reconnects is not None and attempt >= self.max_reconnects:
                self.log.warning("give_up %s", kv(attempts=attempt))
                break

    # === Verbindung ===========================================================

    async def _connect(self, client: object) -> None:
        result = client.connect()  # kann Coroutine oder Task liefern
        while inspect.isawaitable(result):
            result = await result  # blockiert bis zum Disconnect

    def _backoff(self, attempt: int) -> float:
        base = min(self.backoff_max, self.backoff_base * (2 ** attempt))
        return base * (0.5 + random.random() * 0.5)  # Jitter 50-100 %

    # === Verdrahtung ==========================================================

    def _wire(self, client: object) -> None:
        classes = self._event_classes or self._default_event_classes()
        add = client.add_listener
        for name, mapper in MAPPERS.items():
            if name in classes:
                add(classes[name], self._make_handler(mapper))
        if "connect" in classes:
            add(classes["connect"], self._on_connect)
        if "disconnect" in classes:
            add(classes["disconnect"], self._on_disconnect)

    def _make_handler(self, mapper: Callable[[object], Event | None]):
        async def handler(raw: object) -> None:
            try:
                event = mapper(raw)
            except Exception:  # noqa: BLE001 — kaputtes Event darf nicht crashen
                self.log.exception("map_error %s", kv(mapper=getattr(mapper, "__name__", "?")))
                return
            if event is not None:
                await self._emit(event)
        return handler

    async def _emit(self, event: Event) -> None:
        try:
            await self.bus.publish(event)
        except Exception:  # noqa: BLE001
            self.log.exception("emit_error %s", kv(event=event.name))

    async def _on_connect(self, raw: object) -> None:
        self.log.info("connected %s", kv(unique_id=self.unique_id))

    async def _on_disconnect(self, raw: object) -> None:
        self.log.info("disconnect_event %s", kv(unique_id=self.unique_id))

    # === echte TikTokLive-Anbindung (lazy) ====================================

    def _make_client(self) -> object:
        if self._client_factory is not None:
            return self._client_factory()
        from TikTokLive import TikTokLiveClient  # lazy
        if self.euler_api_key:
            os.environ.setdefault("SIGN_API_KEY", self.euler_api_key)
        return TikTokLiveClient(unique_id=self.unique_id)

    def _default_event_classes(self) -> dict[str, object]:
        from TikTokLive.events import (  # lazy
            CommentEvent, ConnectEvent, DisconnectEvent, FollowEvent,
            GiftEvent, JoinEvent, LikeEvent,
        )
        return {
            "comment": CommentEvent, "gift": GiftEvent, "like": LikeEvent,
            "follow": FollowEvent, "join": JoinEvent,
            "connect": ConnectEvent, "disconnect": DisconnectEvent,
        }


def main() -> None:  # pragma: no cover — Live-Betrieb (Deployment)
    """Startet den Listener + die Engine gegen den echten TikTok-Stream."""
    import asyncio as _asyncio

    from app.config import Config
    from app.eventbus import EventBus
    from app.logging_config import setup_logging
    from game.engine import GameEngine

    config = Config.load()
    setup_logging(config)
    log = logging.getLogger("tiktok.main")
    if not config.tiktok_unique_id:
        log.error("no_unique_id %s", kv(hint="TIKTOK_UNIQUE_ID in .env setzen"))
        return

    bus = EventBus()
    GameEngine(bus)  # abonniert Chat/Gift/Join
    listener = TikTokListener(bus, config.tiktok_unique_id,
                              euler_api_key=config.euler_api_key)
    log.info("listener_start %s", kv(unique_id=config.tiktok_unique_id))
    try:
        _asyncio.run(listener.run())
    except KeyboardInterrupt:
        listener.stop()


if __name__ == "__main__":  # pragma: no cover
    main()
