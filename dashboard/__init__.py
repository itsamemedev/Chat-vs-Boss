"""Flask-App-Factory fuer das Admin-Dashboard (Port 8060)."""

from __future__ import annotations

import logging

from flask import Flask
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_login import LoginManager

from app.config import Config
from app.database import make_engine, make_session_factory
from dashboard.auth import AdminUser, resolve_password_hash
from dashboard.routes import register_routes
from dashboard.runner import GameRunner

login_manager = LoginManager()
limiter = Limiter(key_func=get_remote_address, default_limits=["240 per minute"])


def create_app(*, config: Config | None = None, runner: GameRunner | None = None,
               session_factory=None, overrides: dict | None = None) -> Flask:
    config = config or Config.load()
    app = Flask(__name__, template_folder="../templates", static_folder="../static")

    app.config.update(
        SECRET_KEY=config.dashboard_secret_key,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=config.is_production,
        WTF_CSRF_ENABLED=True,
        RATELIMIT_ENABLED=True,
    )
    if overrides:
        app.config.update(overrides)

    # Admin-User
    password_hash = resolve_password_hash(
        config.dashboard_admin_password_hash, config.is_production)
    app.admin_user = AdminUser(config.dashboard_admin_user, password_hash)

    # Runner (Engine)
    app.runner = runner or GameRunner()

    # DB-Session-Factory (Config-getrieben, ausser in Tests injiziert)
    app.session_factory = session_factory or make_session_factory(
        make_engine(config.database_url))

    # Extensions
    from flask_wtf import CSRFProtect
    CSRFProtect(app)
    login_manager.init_app(app)
    login_manager.login_view = "routes.login"
    limiter.init_app(app)

    @login_manager.user_loader
    def load_user(user_id: str):
        return app.admin_user if user_id == app.admin_user.id else None

    register_routes(app, limiter)
    logging.getLogger("dashboard").info("dashboard_ready port=%s", config.dashboard_port)
    return app
