"""Startet das Dashboard im Live-Modus (Autotick).

    python -m dashboard          # Dev-Server auf DASHBOARD_PORT (Standard 8060)

Fuer Produktion via Gunicorn: `gunicorn 'dashboard:create_app()'` (siehe Phase 10).
Da SSE eine langlebige Verbindung haelt, in Prod einen gevent-/mehrfach-Worker nutzen.
"""

from __future__ import annotations

import logging

from app.config import Config
from app.logging_config import setup_logging
from dashboard import create_app
from dashboard.runner import GameRunner


def main() -> None:  # pragma: no cover — Dev-Server
    config = Config.load()
    setup_logging(config)
    runner = GameRunner(autotick=True)
    runner.start()
    app = create_app(config=config, runner=runner)
    logging.getLogger("dashboard").info("serving port=%s", config.dashboard_port)
    app.run(host="0.0.0.0", port=config.dashboard_port, threaded=True)


if __name__ == "__main__":  # pragma: no cover
    main()
