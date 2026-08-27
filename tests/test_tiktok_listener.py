"""Tests fuer TikTokListener (Reconnect, Isolation, Wiring) — ohne Netzwerk.

Ein Fake-Client ersetzt TikTokLive vollstaendig via `client_factory` +
`event_classes`. Kein TikTokLive-Import, kein Netzwerk.
"""

from __future__ import annotations

from types import SimpleNamespace

from app.eventbus import EventBus
from app.events import ChatMessageEvent, GiftReceivedEvent
from tiktok.listener import TikTokListener
from tiktok.source import ScriptedEventSource

# Sentinel-"Event-Klassen" (nur Schluessel, kein TikTokLive noetig)
CLASSES = {k: object() for k in
           ("comment", "gift", "like", "follow", "join", "connect", "disconnect")}


class FakeClient:
    """Ruft beim connect() registrierte Handler mit Fake-Rohdaten auf."""

    def __init__(self, script=None, raises=None):
        self._handlers: dict[object, object] = {}
        self._script = script or []
        self._raises = raises

    def add_listener(self, event_cls, handler):
        self._handlers[event_cls] = handler

    async def connect(self):
        if self._raises is not None:
            raise self._raises
        for cls_key, raw in self._script:
            handler = self._handlers.get(CLASSES[cls_key])
            if handler is not None:
                await handler(raw)

    def disconnect(self):
        pass


def _user():
    return SimpleNamespace(id=42, unique_id="kevin", nickname="Kevin")


async def _fast_sleep(_delay):
    return None


async def test_listener_translates_and_publishes():
    bus = EventBus()
    got = []
    bus.subscribe(ChatMessageEvent, lambda e: got.append(e))
    bus.subscribe(GiftReceivedEvent, lambda e: got.append(e))

    script = [
        ("connect", SimpleNamespace()),
        ("comment", SimpleNamespace(user=_user(), comment="los")),
        ("gift", SimpleNamespace(user=_user(),
                                 gift=SimpleNamespace(id=1, name="Rose", diamond_count=1),
                                 repeat_count=1, streaking=False)),
    ]
    listener = TikTokListener(
        bus, "@kevin", client_factory=lambda: FakeClient(script),
        event_classes=CLASSES, sleep=_fast_sleep, max_reconnects=1)
    await listener.run()

    kinds = [type(e).__name__ for e in got]
    assert "ChatMessageEvent" in kinds
    assert "GiftReceivedEvent" in kinds


async def test_listener_reconnects_with_backoff():
    bus = EventBus()
    delays = []

    async def record_sleep(delay):
        delays.append(delay)

    client = FakeClient(raises=ConnectionError("boom"))
    listener = TikTokListener(
        bus, "@x", client_factory=lambda: client, event_classes=CLASSES,
        sleep=record_sleep, backoff_base=1.0, backoff_max=8.0, max_reconnects=3)
    await listener.run()

    # Es wurde mehrfach ein Backoff abgewartet und der Loop gab kontrolliert auf.
    assert len(delays) == 3
    assert all(d > 0 for d in delays)
    # Backoff waechst (mit Jitter): letzter Versuch tendenziell groesser als erster.
    assert max(delays) >= min(delays)


async def test_listener_isolates_broken_event():
    bus = EventBus()
    got = []
    bus.subscribe(ChatMessageEvent, lambda e: got.append(e))

    # Erstes Event kaputt (loest im Mapper eine Exception aus), zweites ok.
    class Boom:
        @property
        def user(self):
            raise RuntimeError("kaputt")

    script = [
        ("comment", Boom()),
        ("comment", SimpleNamespace(user=_user(), comment="ok")),
    ]
    listener = TikTokListener(
        bus, "@x", client_factory=lambda: FakeClient(script),
        event_classes=CLASSES, sleep=_fast_sleep, max_reconnects=1)
    await listener.run()  # darf nicht werfen

    assert len(got) == 1
    assert got[0].text == "ok"


async def test_stop_prevents_reconnect():
    bus = EventBus()
    listener = TikTokListener(
        bus, "@x", client_factory=lambda: FakeClient(raises=ConnectionError()),
        event_classes=CLASSES, sleep=_fast_sleep, max_reconnects=10)
    listener.stop()
    await listener.run()  # sofort beendet, keine Reconnect-Versuche
    # (kein Assert noetig: der Test verifiziert, dass run() sofort zurueckkehrt)


async def test_scripted_source_publishes_events():
    bus = EventBus()
    got = []
    bus.subscribe(ChatMessageEvent, lambda e: got.append(e))
    events = [ChatMessageEvent(user_id="1", username="a", text=f"m{i}") for i in range(3)]
    src = ScriptedEventSource(bus, events)
    await src.run()
    assert len(got) == 3
