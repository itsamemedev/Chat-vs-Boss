"""Dashboard-Routen: Live, SSE, Datenseiten, God-Mode."""

from __future__ import annotations

import json
import time

from flask import (
    Blueprint,
    Response,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    stream_with_context,
    url_for,
)
from flask_login import current_user, login_required, login_user, logout_user

from app.models import Boss, Gift, Player, Round, Setting, StatusEffect
from dashboard.auth import LoginForm

bp = Blueprint("routes", __name__)


def register_routes(app, limiter):
    app.register_blueprint(bp)
    # strengere Limits fuer Login und God-Mode
    limiter.limit("10 per minute")(app.view_functions["routes.login"])
    for name in list(app.view_functions):
        if name.startswith("routes.test_"):
            limiter.limit("60 per minute")(app.view_functions[name])


# === Auth =====================================================================

@bp.route("/login", methods=["GET", "POST"])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        admin = current_app.admin_user
        if form.username.data == admin.username and admin.check_password(form.password.data):
            login_user(admin)
            return redirect(url_for("routes.live"))
        flash("Falscher Benutzer oder Passwort.", "error")
    return render_template("login.html", form=form)


@bp.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("routes.login"))


# === Live-Dashboard + SSE =====================================================

@bp.route("/")
@login_required
def live():
    return render_template("live.html", snap=current_app.runner.snapshot())


@bp.route("/stream")
@login_required
def stream():
    runner = current_app.runner
    once = request.args.get("once") == "1"

    @stream_with_context
    def gen():
        while True:
            payload = json.dumps(runner.snapshot())
            yield f"data: {payload}\n\n"
            if once:
                break
            time.sleep(1.0)

    return Response(gen(), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# === Datenseiten (DB) =========================================================

def _session():
    return current_app.session_factory()


@bp.route("/players")
@login_required
def players():
    # In-Memory-Roster (Live) + persistente Spieler (DB, ab Phase 9 gefuellt).
    roster = current_app.runner.engine.registry.present_players()
    rows = [[p.username, p.class_id, p.level, round(p.round_damage)] for p in roster]
    s = _session()
    try:
        db_count = s.query(Player).count()
    finally:
        s.close()
    return render_template("table.html", title="Spieler (Live-Roster)",
                           note=f"{db_count} persistente Spieler in der DB.",
                           columns=["Name", "Klasse", "Level", "Rundenschaden"], rows=rows)


@bp.route("/bosses")
@login_required
def bosses():
    s = _session()
    try:
        rows = [[b.id, b.name, b.tier, b.sprite_set] for b in s.query(Boss).all()]
    finally:
        s.close()
    snap = current_app.runner.snapshot()
    note = "Kein Boss-Template in der DB." if not rows else ""
    if snap.get("active"):
        b = snap["boss"]
        note = f"Live-Boss: {b['name']} (Tier {b['tier']}, HP {b['hp']}/{b['hp_max']})."
    return render_template("table.html", title="Bosse",
                           note=note, columns=["ID", "Name", "Tier", "Sprites"], rows=rows)


@bp.route("/gifts")
@login_required
def gifts():
    s = _session()
    try:
        rows = [[g.tiktok_gift_id, g.name, g.coin_value, g.action_type,
                 g.buff_id or "", g.debuff_id or ""] for g in s.query(Gift).all()]
    finally:
        s.close()
    return render_template("table.html", title="Gifts (DB-getrieben)",
                           note="Echte TikTok-Gift-IDs ab Phase 5; hier Platzhalter.",
                           columns=["TikTok-ID", "Name", "Coins", "Aktion", "Buff", "Debuff"],
                           rows=rows)


@bp.route("/rounds")
@login_required
def rounds():
    s = _session()
    try:
        rows = [[r.id, str(r.started_at)[:19], r.result or "-",
                 r.mvp_player_id or "-"] for r in
                s.query(Round).order_by(Round.id.desc()).limit(50).all()]
    finally:
        s.close()
    return render_template("table.html", title="Rundenhistorie",
                           note="Persistenz der Runden folgt in Phase 9.",
                           columns=["ID", "Start", "Ergebnis", "MVP"], rows=rows)


@bp.route("/settings")
@login_required
def settings():
    s = _session()
    try:
        rows = [[st.key, json.dumps(st.value), st.description]
                for st in s.query(Setting).order_by(Setting.key).all()]
    finally:
        s.close()
    return render_template("table.html", title="Game-Konfiguration",
                           note="Live-Bearbeitung folgt (aktuell nur Anzeige).",
                           columns=["Key", "Wert", "Beschreibung"], rows=rows)


# === God-Mode / Test ==========================================================

@bp.route("/test")
@login_required
def test():
    s = _session()
    try:
        effects = [(e.id, e.kind) for e in s.query(StatusEffect).order_by(StatusEffect.id).all()]
    finally:
        s.close()
    return render_template("test.html", snap=current_app.runner.snapshot(), effects=effects)


def _back():
    return redirect(url_for("routes.test"))


@bp.route("/test/round/start", methods=["POST"])
@login_required
def test_round_start():
    current_app.runner.start_round()
    flash("Runde gestartet.", "ok")
    return _back()


@bp.route("/test/round/stop", methods=["POST"])
@login_required
def test_round_stop():
    current_app.runner.stop_round(request.form.get("result", "loss"))
    flash("Runde beendet.", "ok")
    return _back()


@bp.route("/test/boss/spawn", methods=["POST"])
@login_required
def test_boss_spawn():
    current_app.runner.spawn_boss(int(request.form.get("tier", 2)))
    flash("Boss gespawnt.", "ok")
    return _back()


@bp.route("/test/boss/kill", methods=["POST"])
@login_required
def test_boss_kill():
    current_app.runner.kill_boss()
    flash("Boss getoetet.", "ok")
    return _back()


@bp.route("/test/player/create", methods=["POST"])
@login_required
def test_player_create():
    import random
    uid = request.form.get("user_id") or f"god_{random.randint(1000, 999999)}"
    current_app.runner.create_player(uid, request.form.get("username") or uid)
    flash(f"Spieler {uid} erzeugt.", "ok")
    return _back()


@bp.route("/test/xp", methods=["POST"])
@login_required
def test_xp():
    current_app.runner.give_xp(request.form.get("user_id", ""),
                               int(request.form.get("amount", 100)))
    flash("XP vergeben.", "ok")
    return _back()


@bp.route("/test/gift", methods=["POST"])
@login_required
def test_gift():
    import random
    uid = request.form.get("user_id") or f"god_{random.randint(1000, 999999)}"
    current_app.runner.simulate_gift(int(request.form.get("coin_value", 5)), uid, uid)
    flash("Gift simuliert.", "ok")
    return _back()


@bp.route("/test/effect", methods=["POST"])
@login_required
def test_effect():
    current_app.runner.apply_effect(request.form.get("effect_id", ""),
                                    request.form.get("target", "boss"))
    flash("Effekt angewendet.", "ok")
    return _back()
