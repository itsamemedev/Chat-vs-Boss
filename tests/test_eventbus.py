"""Tests fuer den EventBus: Zustellung, Subklassen-Dispatch, Isolation."""

from __future__ import annotations

from app.eventbus import EventBus
from app.events import ChatMessageEvent, Event, GiftReceivedEvent


async def test_sync_handler_receives_event():
    bus = EventBus()
    received: list[Event] = []

    def handler(event: Event) -> None:
        received.append(event)

    bus.subscribe(ChatMessageEvent, handler)
    await bus.publish(ChatMessageEvent(user_id="1", username="a", text="hi"))

    assert len(received) == 1
    assert received[0].text == "hi"


async def test_async_handler_receives_event():
    bus = EventBus()
    received: list[Event] = []

    async def handler(event: Event) -> None:
        received.append(event)

    bus.subscribe(ChatMessageEvent, handler)
    await bus.publish(ChatMessageEvent(user_id="1", username="a", text="hi"))

    assert len(received) == 1


async def test_base_class_subscription_catches_all():
    bus = EventBus()
    seen: list[str] = []

    def catch_all(event: Event) -> None:
        seen.append(event.name)

    bus.subscribe(Event, catch_all)
    await bus.publish(ChatMessageEvent(user_id="1", username="a", text="hi"))
    await bus.publish(GiftReceivedEvent(user_id="1", username="a",
                                        gift_id=5655, gift_name="Rose"))

    assert seen == ["ChatMessageEvent", "GiftReceivedEvent"]


async def test_specific_handler_not_called_for_other_type():
    bus = EventBus()
    calls: list[Event] = []

    bus.subscribe(GiftReceivedEvent, calls.append)
    await bus.publish(ChatMessageEvent(user_id="1", username="a", text="hi"))

    assert calls == []


async def test_failing_handler_does_not_break_others():
    bus = EventBus()
    ok_calls: list[Event] = []

    def boom(event: Event) -> None:
        raise RuntimeError("kaputt")

    def fine(event: Event) -> None:
        ok_calls.append(event)

    bus.subscribe(ChatMessageEvent, boom)
    bus.subscribe(ChatMessageEvent, fine)

    # Darf NICHT werfen — Bus isoliert die Exception.
    await bus.publish(ChatMessageEvent(user_id="1", username="a", text="hi"))

    assert len(ok_calls) == 1


async def test_unsubscribe_stops_delivery():
    bus = EventBus()
    calls: list[Event] = []

    bus.subscribe(ChatMessageEvent, calls.append)
    bus.unsubscribe(ChatMessageEvent, calls.append)
    await bus.publish(ChatMessageEvent(user_id="1", username="a", text="hi"))

    assert calls == []


async def test_handlers_called_in_registration_order():
    bus = EventBus()
    order: list[int] = []

    bus.subscribe(ChatMessageEvent, lambda e: order.append(1))
    bus.subscribe(ChatMessageEvent, lambda e: order.append(2))
    bus.subscribe(ChatMessageEvent, lambda e: order.append(3))

    await bus.publish(ChatMessageEvent(user_id="1", username="a", text="hi"))

    assert order == [1, 2, 3]
