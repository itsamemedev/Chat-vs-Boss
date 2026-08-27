"""Strukturiertes Logging.

Format (einzeilig, gut greppbar):

    2026-08-27 15:30:21 | INFO    | listener | GiftReceived user=@Kevin gift=Rose value=1

Konsole immer, rotierende Datei optional (config.log_to_file).
"""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.config import Config

_LOG_FORMAT = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

_MAX_BYTES = 10 * 1024 * 1024  # 10 MB pro Logdatei
_BACKUP_COUNT = 5


def kv(**fields: object) -> str:
    """Rendert Key/Value-Felder fuer strukturierte Logzeilen.

    >>> kv(user="@Kevin", gift="Rose", value=1)
    'user=@Kevin gift=Rose value=1'
    """
    parts: list[str] = []
    for key, value in fields.items():
        text = str(value)
        if text == "" or " " in text:
            text = f'"{text}"'
        parts.append(f"{key}={text}")
    return " ".join(parts)


def setup_logging(config: "Config") -> None:
    """Konfiguriert den Root-Logger idempotent (mehrfacher Aufruf ist sicher)."""
    root = logging.getLogger()
    root.setLevel(getattr(logging, config.log_level, logging.INFO))

    # Bestehende Handler entfernen -> kein doppeltes Logging bei Reload.
    for handler in list(root.handlers):
        root.removeHandler(handler)

    formatter = logging.Formatter(fmt=_LOG_FORMAT, datefmt=_DATE_FORMAT)

    console = logging.StreamHandler(stream=sys.stdout)
    console.setFormatter(formatter)
    root.addHandler(console)

    if config.log_to_file:
        log_dir = Path(config.log_dir)
        log_dir.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            log_dir / "chat_vs_boss.log",
            maxBytes=_MAX_BYTES,
            backupCount=_BACKUP_COUNT,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)
        root.addHandler(file_handler)
