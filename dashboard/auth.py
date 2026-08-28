"""Dashboard-Auth: ein Admin-Benutzer, Passwort gehasht (Werkzeug/scrypt).

Der Passwort-Hash kommt aus `DASHBOARD_ADMIN_PASSWORD_HASH`. Ist keiner gesetzt,
wird im Nicht-Prod-Betrieb ein Default-Passwort ("admin") gehasht und eine
Warnung geloggt. In Produktion ohne Hash schlaegt der Start fehl.
"""

from __future__ import annotations

import logging

from flask_login import UserMixin
from flask_wtf import FlaskForm
from werkzeug.security import check_password_hash, generate_password_hash
from wtforms import PasswordField, StringField
from wtforms.validators import DataRequired

log = logging.getLogger("dashboard.auth")

_DEV_DEFAULT_PASSWORD = "admin"


class AdminUser(UserMixin):
    def __init__(self, username: str, password_hash: str) -> None:
        self.id = username
        self.username = username
        self._password_hash = password_hash

    def check_password(self, password: str) -> bool:
        return check_password_hash(self._password_hash, password)


def resolve_password_hash(configured_hash: str, is_production: bool) -> str:
    """Liefert den zu verwendenden Passwort-Hash (oder wirft in Prod ohne Hash)."""
    if configured_hash:
        return configured_hash
    if is_production:
        raise RuntimeError(
            "DASHBOARD_ADMIN_PASSWORD_HASH muss in Produktion gesetzt sein. "
            "Erzeugen: python -c \"from werkzeug.security import generate_password_hash "
            "as h; print(h('DEIN_PASSWORT'))\"")
    log.warning("auth_dev_default password=%r — nur fuer Entwicklung!",
                _DEV_DEFAULT_PASSWORD)
    return generate_password_hash(_DEV_DEFAULT_PASSWORD)


class LoginForm(FlaskForm):
    username = StringField("Benutzer", validators=[DataRequired()])
    password = PasswordField("Passwort", validators=[DataRequired()])
