"""Zentrale, typisierte Konfiguration.

Alle Laufzeit-Infrastruktur-Werte kommen aus Umgebungsvariablen (via `.env`).
Spielbalance-Werte (XP-Kurven, Boss-Skalierung, Timings) gehören NICHT hierher,
sondern spaeter in die DB-Tabelle `settings` (Live-tunebar ueber das Dashboard).

Bewusst nur eine externe Abhaengigkeit: python-dotenv.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

_DEFAULT_SECRET = "change-me-in-production"


def _get_str(key: str, default: str) -> str:
    value = os.getenv(key)
    return value if value is not None and value != "" else default


def _get_int(key: str, default: int) -> int:
    raw = os.getenv(key)
    if raw is None or raw == "":
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ValueError(f"Env {key!r} muss eine Ganzzahl sein, war {raw!r}") from exc


def _get_bool(key: str, default: bool) -> bool:
    raw = os.getenv(key)
    if raw is None or raw == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Config:
    """Unveraenderliche Laufzeit-Konfiguration."""

    # --- Allgemein ---
    app_env: str            # "development" | "production"
    log_level: str          # DEBUG | INFO | WARNING | ERROR
    log_dir: Path
    log_to_file: bool

    # --- Persistenz / Bus (spaetere Phasen) ---
    database_url: str       # Dev: sqlite:///... | Prod: mysql+pymysql://...  (MariaDB)
    redis_url: str          # ab Phase 9

    # --- Dashboard ---
    dashboard_port: int
    dashboard_secret_key: str
    dashboard_admin_user: str
    dashboard_admin_password_hash: str

    # --- TikTok / Euler Stream (ab Phase 5) ---
    tiktok_unique_id: str
    euler_api_key: str

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @classmethod
    def load(cls, env_file: str | os.PathLike[str] | None = ".env") -> "Config":
        """Laedt Werte aus `.env` (falls vorhanden) + Umgebung. Env schlaegt Datei."""
        if env_file is not None and Path(env_file).exists():
            load_dotenv(env_file, override=False)

        config = cls(
            app_env=_get_str("APP_ENV", "development"),
            log_level=_get_str("LOG_LEVEL", "INFO").upper(),
            log_dir=Path(_get_str("LOG_DIR", "logs")),
            log_to_file=_get_bool("LOG_TO_FILE", True),
            database_url=_get_str("DATABASE_URL", "sqlite:///chat_vs_boss.db"),
            redis_url=_get_str("REDIS_URL", "redis://localhost:6379/0"),
            dashboard_port=_get_int("DASHBOARD_PORT", 8060),
            dashboard_secret_key=_get_str("DASHBOARD_SECRET_KEY", _DEFAULT_SECRET),
            dashboard_admin_user=_get_str("DASHBOARD_ADMIN_USER", "admin"),
            dashboard_admin_password_hash=_get_str("DASHBOARD_ADMIN_PASSWORD_HASH", ""),
            tiktok_unique_id=_get_str("TIKTOK_UNIQUE_ID", ""),
            euler_api_key=_get_str("EULER_API_KEY", ""),
        )
        config.validate()
        return config

    def validate(self) -> None:
        """Harte Fehler nur dort, wo ein Fehlstart wirklich gefaehrlich waere."""
        if self.log_level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError(f"Ungueltiges LOG_LEVEL: {self.log_level!r}")
        if self.dashboard_port <= 0 or self.dashboard_port > 65535:
            raise ValueError(f"Ungueltiger DASHBOARD_PORT: {self.dashboard_port}")
        if self.is_production and self.dashboard_secret_key == _DEFAULT_SECRET:
            raise ValueError(
                "In Produktion muss DASHBOARD_SECRET_KEY gesetzt sein "
                "(nicht der Default)."
            )
