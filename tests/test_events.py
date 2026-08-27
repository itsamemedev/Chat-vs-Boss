"""Tests fuer die Event-Dataclasses."""

from __future__ import annotations

from datetime import datetime

import pytest

from app.events import ChatMessageEvent, Event, GiftReceivedEvent


def test_name_property():
    event = ChatMessageEvent(user_id="1", username="a", text="hi")
    assert event.name == "ChatMessageEvent"


def test_timestamp_auto_set():
    event = ChatMessageEvent(user_id="1", username="a", text="hi")
    assert isinstance(event.timestamp, datetime)
    assert event.timestamp.tzinfo is not None  # UTC-aware


def test_events_are_frozen():
    event = ChatMessageEvent(user_id="1", username="a", text="hi")
    with pytest.raises(Exception):
        event.text = "geaendert"  # type: ignore[misc]


def test_defaults_on_gift():
    event = GiftReceivedEvent(user_id="1", username="a", gift_id=5655, gift_name="Rose")
    assert event.repeat_count == 1
    assert event.coin_value == 0


def test_subclass_of_event():
    event = ChatMessageEvent(user_id="1", username="a", text="hi")
    assert isinstance(event, Event)
