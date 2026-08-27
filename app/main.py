"""Einstiegspunkt des Skeletons.

In Phase 1 gibt es noch keinen Listener und keine Engine. `main` verdrahtet
Config -> Logging -> EventBus -> AuditLogger und demonstriert die Pipeline mit
ein paar Beispiel-Events, damit du das Fundament laufen siehst.

Start:  python -m app.main
"""

from __future__ import annotations

import asyncio
import logging

from app.audit import AuditLogger
from app.config import Config
from app.eventbus import EventBus
from app.events import (
    ChatMessageEvent,
    GiftReceivedEvent,
    PlayerJoinedEvent,
    RoundEndedEvent,
    RoundStartedEvent,
)
from app.logging_config import kv, setup_logging


def build_bus() -> EventBus:
    """Erzeugt den Bus und registriert die Kern-Subscriber. Wiederverwendbar in Tests."""
    bus = EventBus()
    AuditLogger(bus)
    return bus


async def run() -> None:
    config = Config.load()
    setup_logging(config)
    log = logging.getLogger("main")
    log.info("boot %s", kv(env=config.app_env, log_level=config.log_level,
                           dashboard_port=config.dashboard_port))

    bus = build_bus()

    # --- Demo-Pipeline (wird in Phase 5 durch echte TikTok-Events ersetzt) ---
    await bus.publish(RoundStartedEvent(round_id=1, boss_name="Ashen Warden"))
    await bus.publish(PlayerJoinedEvent(user_id="7100000000000000000", username="kevin"))
    await bus.publish(ChatMessageEvent(user_id="7100000000000000000",
                                       username="kevin", text="los gehts"))
    await bus.publish(GiftReceivedEvent(user_id="7100000000000000000", username="kevin",
                                        gift_id=5655, gift_name="Rose",
                                        repeat_count=1, coin_value=1))
    await bus.publish(RoundEndedEvent(round_id=1, result="win", mvp_username="kevin"))

    log.info("shutdown %s", kv(reason="demo_complete"))


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
