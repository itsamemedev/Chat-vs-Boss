"""Tests fuer das Flask-Dashboard."""

from __future__ import annotations

import json

import pytest
from werkzeug.security import generate_password_hash

from app.config import Config
from app.database import init_db, make_engine, make_session_factory
from app.seed import seed_defaults
from dashboard import create_app
from dashboard.runner import GameRunner

ADMIN_PW = "testpass"


@pytest.fixture()
def app():
    # Config mit bekanntem Admin-Hash + Test-Overrides (CSRF/Rate-Limit aus).
    cfg = Config.load(env_file=None)
    object.__setattr__(cfg, "dashboard_admin_password_hash",
                       generate_password_hash(ADMIN_PW))

    engine = make_engine("sqlite:///:memory:")
    init_db(engine)
    sf = make_session_factory(engine)
    s = sf()
    seed_defaults(s)
    s.commit()
    s.close()

    application = create_app(
        config=cfg, runner=GameRunner(), session_factory=sf,
        overrides={"WTF_CSRF_ENABLED": False, "RATELIMIT_ENABLED": False,
                   "TESTING": True})
    return application


@pytest.fixture()
def client(app):
    return app.test_client()


def _login(client, pw=ADMIN_PW):
    return client.post("/login", data={"username": "admin", "password": pw},
                       follow_redirects=False)


def test_requires_login(client):
    r = client.get("/")
    assert r.status_code == 302
    assert "/login" in r.headers["Location"]


def test_login_success_and_failure(client):
    assert _login(client, "wrong").status_code == 200  # bleibt auf Login
    r = _login(client)
    assert r.status_code == 302  # -> live
    assert client.get("/").status_code == 200


def test_data_pages(client):
    _login(client)
    assert b"Rose" in client.get("/gifts").data  # geseedeter Platzhalter
    assert b"round.duration_sec" in client.get("/settings").data
    assert client.get("/players").status_code == 200
    assert client.get("/rounds").status_code == 200
    assert client.get("/bosses").status_code == 200


def test_godmode_start_round_and_gift(client, app):
    _login(client)
    app.runner.create_player("god_1", "Tester")
    client.post("/test/round/start")
    snap = app.runner.snapshot()
    assert snap["active"] is True
    hp_before = snap["boss"]["hp"]
    client.post("/test/gift", data={"coin_value": "50", "user_id": "god_1"})
    assert app.runner.snapshot()["boss"]["hp"] <= hp_before


def test_godmode_kill_boss_escalates(client, app):
    _login(client)
    app.runner.create_player("god_1", "Tester")
    client.post("/test/round/start")
    tier_before = app.runner.snapshot()["boss"]["tier"]
    client.post("/test/boss/kill")
    snap = app.runner.snapshot()
    # Eskalation (staerkerer Boss) oder Runde gewonnen
    assert snap["boss"]["tier"] > tier_before or snap.get("bosses_defeated", 0) >= 1


def test_godmode_apply_debuff(client, app):
    _login(client)
    app.runner.create_player("god_1", "Tester")
    client.post("/test/round/start")
    client.post("/test/effect", data={"effect_id": "vulnerability", "target": "boss"})
    assert "vulnerability" in app.runner.snapshot()["boss_debuffs"]


def test_sse_once(client, app):
    _login(client)
    app.runner.create_player("god_1", "Tester")
    client.post("/test/round/start")
    r = client.get("/stream?once=1")
    assert r.status_code == 200
    assert r.mimetype == "text/event-stream"
    body = r.get_data(as_text=True)
    assert body.startswith("data: ")
    payload = json.loads(body[len("data: "):].strip())
    assert payload["active"] is True


def test_logout(client):
    _login(client)
    assert client.get("/logout").status_code == 302
    assert client.get("/").status_code == 302  # wieder ausgeloggt
