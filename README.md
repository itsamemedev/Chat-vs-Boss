# Chat vs Boss

Serverseitiges, animiertes 2D-Fantasy-Minispiel fuer TikTok LIVE.
Kein OBS. Ubuntu 26.04. CPU-only. Admin-Dashboard auf Port 8060.

Vollstaendiges Konzept: siehe `CONCEPT.md`.

## Phase 1 — Fundament

Enthaelt: Projekt-Skeleton, typisierte Config aus `.env`, strukturiertes
Logging, den internen asynchronen Event-Bus (mit Exception-Isolation) und einen
Audit-Logger.

### Setup

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

### Starten (Demo-Pipeline)

```bash
python -m app.main
```

Erwartete Ausgabe: Boot-Zeile, dann je eine Audit-Zeile pro Demo-Event
(RoundStarted, PlayerJoined, ChatMessage, GiftReceived, RoundEnded), dann
Shutdown.

### Tests

```bash
python -m pytest -v
```

## Phase 2 — Datenbank

SQLAlchemy-2.0-ORM (18 Tabellen), Alembic-Migrationen, SQLite (Dev) ↔ MariaDB (Prod).

### DB initialisieren (Dev, SQLite)

```bash
python -m app.initdb          # Migration -> head + Seed (6 Klassen, Default-Settings)
```

### Migrationen (Alembic)

```bash
alembic upgrade head          # Schema aktualisieren
alembic downgrade base        # zuruecksetzen
alembic revision --autogenerate -m "beschreibung"   # neue Migration
alembic check                 # Modelle == Migration?
```

### MariaDB (Prod)

Datenbank mit utf8mb4 anlegen:

```sql
CREATE DATABASE chat_vs_boss CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

Dann in `.env`:

```
DATABASE_URL=mysql+pymysql://user:pass@localhost:3306/chat_vs_boss?charset=utf8mb4
```

`alembic upgrade head && python -m app.initdb --seed-only`.

## Phase 3 — Engine (headless Simulation)

Deterministische, DB-freie Game-Engine ueber den Event-Bus: automatische Klassen-/
Stat-Vergabe, XP/Level-Ups (mit Chat-Anti-Spam), Status-Effekte (DoT/Stacking/
Immunitaet), Combat, Combo, Boss-KI mit Phasen/Enrage/Eskalation, Festungs-HP und
MVP. Keine neuen Abhaengigkeiten (reines Python).

### Balancing-Simulation

```bash
python -m game.simulation --rounds 200 --sweep
```

Erzeugt virtuelle Zuschauer, treibt Joins/Chat/Gifts (seeded, reproduzierbar) und
faehrt viele Runden ohne Echtzeit. `--sweep` vergleicht toten / mittleren / aktiven
Chat.

**Design-Entscheidung (Verfeinerung ggue. Konzept E):** Boss-HP skaliert
selbstnormalisierend an der Team-DPS auf eine Ziel-Clear-Zeit (statt an der
Level-Summe) — kein Runaway bei viralen Streams. **Win = Festung ueberlebt die
5 Minuten; Loss = Festung faellt.** Boss-Kills eskalieren (staerkerer Boss in der
Restzeit) und erhoehen den Score.

**Offener Balancing-Punkt (fuer Phase 32):** Der Simulator zeigt aktuell einen
scharfen Aktivitaets-Schwellenwert (fast binaeres Win/Loss) und sehr grosse
absolute Boss-HP, gegen die DoT-Debuffs kaum ins Gewicht fallen. Das ist ein
bewusst offener Punkt — die dedizierte Balancing-Phase glaettet die Kurve und
skaliert Debuffs mit.

## Phase 4 — Gift-, Combo- & Team-System

Vollstaendig an die Engine angebunden, keine neuen Abhaengigkeiten.

* **Gift -> Aktion** (nicht Wert 1:1 Schaden): `game/gifts.py` mit Tier-Regeln nach
  Coin-Wert (Rose->Energie/Combo, klein->Angriff, selten->Debuff, gross->Team-Buff,
  sehr gross->Ultimate). Schaden gedaempft (`base * value^0.7`, gedeckelt). Unbekannte
  Gifts fallen auf Tier-Regeln zurueck; spezifische Gifts kommen als DB-Overrides
  (`GiftCatalog.from_db`) — echte TikTok-IDs ab Phase 5.
* **Team-Buffs**: Berserker (+Team-Schaden), Shield (-Festungs-Schaden), Healing
  (Festungs-Heilung), Gold Rush (+XP am Rundenende), Inferno (+Team-Schaden). Ausgeloest
  durch grosse Gifts **und** durch Combo-Meilensteine (Schwelle konfigurierbar).
* **Combo** verstaerkt jetzt alle Schadensquellen (Chat-Burst, Gift-Burst, Passiv-DPS)
  und triggert bei Erreichen der Schwelle einen Team-Buff — so bleiben kostenlose
  Zuschauer ueber Chat/Combo relevant.
* DB konsistent: `status_effects` (aus dem Engine-Katalog) und Platzhalter-`gifts`
  werden mitgeseedet.

## Phase 5 — TikTok-Listener

Uebersetzt echte TikTok-LIVE-Events in unsere internen Events, mit robustem
Reconnect. Nutzt **TikTokLive 7.x** (verifiziert gegen die echte API).

* `tiktok/events.py` — reine, duck-typed Uebersetzung (kein TikTokLive-Import,
  netzwerkfrei testbar). Streakable Gifts werden nur beim Streak-Ende gezaehlt.
* `tiktok/source.py` — `EventSource`-Abstraktion + `ScriptedEventSource`
  (God-Mode/Tests/Replays). Die Engine kennt die Quelle nie -> austauschbar.
* `tiktok/listener.py` — `TikTokListener` mit Reconnect (exponentielles Backoff +
  Jitter), Exception-Isolation (ein kaputtes Event crasht nichts), Sign-Key via
  `SIGN_API_KEY`. Client/Event-Klassen sind injizierbar -> Tests ohne Netzwerk.

### Live-Betrieb

```bash
# .env: TIKTOK_UNIQUE_ID=@deinaccount  und  EULER_API_KEY=<euler-sign-key>
python -m tiktok.listener
```

**Realitaets-Check (siehe CONCEPT.md, Abschnitt L):** TikTokLive ist ein
Reverse-Engineering-Projekt, haengt am Euler-Stream-Sign-Server und kann bei
TikTok-Protokollaenderungen brechen. Die Simulation (`game/simulation.py`) und
`ScriptedEventSource` sind vollwertige Ersatzquellen.

## Phase 6 — Flask-Admin-Dashboard (Port 8060)

Login/Auth, Live-Daten via SSE, God-Mode.

* `dashboard/runner.py` — `GameRunner`: kapselt Bus+Engine, tickt im Live-Modus in
  einem Hintergrund-Thread (eigene asyncio-Loop) in Echtzeit, haelt Snapshot +
  Event-Log. God-Mode-Aktionen sind thread-sicher.
* `dashboard/__init__.py` — App-Factory: Flask-Login (Passwort gehasht, ein
  Admin), CSRF (Flask-WTF), Rate-Limit (Flask-Limiter), sichere Session-Cookies.
* `dashboard/routes.py` — `/` Live (SSE), `/players` `/bosses` `/gifts` `/rounds`
  `/settings`, `/test` God-Mode.
* Live-Updates via **Server-Sent Events** (`/stream`), kein Seitenreload.
* God-Mode: Runde start/stop, Boss spawn/kill, Spieler erzeugen, XP geben, Gift
  simulieren, Buff/Debuff anwenden — ohne echten TikTok-Traffic.

### Starten

```bash
python -m dashboard          # Dev-Server auf Port 8060 (Autotick, Echtzeit-Runden)
```

Login: Benutzer `admin`, Dev-Passwort `admin` (in Prod `DASHBOARD_ADMIN_PASSWORD_HASH`
setzen). Ästhetik: Terminal/Cyberpunk (Phosphor-Gruen/Neon-Cyan/Magenta, Orbitron +
JetBrains Mono). In Prod SSE mit gevent-Worker + Limiter-Storage (Redis) betreiben.

## Struktur (waechst mit den Phasen)

```
app/
  config.py          # typisierte Config aus .env
  logging_config.py  # strukturiertes Logging + kv()-Helfer
  events.py          # Domain-Events (Vokabular aller Subsysteme)
  eventbus.py        # asynchroner Pub/Sub-Bus
  audit.py           # loggt jedes Event (abonniert Basisklasse Event)
  database.py        # Engine, Base, Session-Factory, cross-DB-Helfer
  models.py          # ORM-Modelle (18 Tabellen)
  seed.py            # Referenzdaten (Klassen, Settings) — idempotent
  initdb.py          # CLI: migrate + seed
  main.py            # Einstiegspunkt / Verdrahtung
game/
  defaults.py        # Klassendaten + Settings (aus BalanceConfig abgeleitet)
  balance.py         # BalanceConfig — kanonische Gameplay-Konstanten
  classes.py         # Klassen laden, Stats ableiten
  skills.py          # Skill-Freischaltung nach Level
  players.py         # Registry: Klassenvergabe, XP/Level, Anti-Spam
  effects.py         # Status-Effekte (Buffs/Debuffs, DoT, Stacking)
  gifts.py           # Gift-Katalog: Tier-Regeln + DB-Overrides, gedaempft
  combat.py          # Combat-Mathematik (Mitigation, Crit-Erwartung)
  boss.py            # Laufzeit-Boss + KI
  round.py           # Rundenzustand (Timer, Phasen, Combo, Festung)
  engine.py          # Orchestrierung (Tick-Loop, Kampf, Eskalation, MVP)
  simulation.py      # Headless-Balancing-Simulation
tiktok/
  events.py          # Uebersetzung TikTokLive-Events -> interne Events
  source.py          # EventSource-Abstraktion + ScriptedEventSource
  listener.py        # TikTokListener mit Reconnect (TikTokLive 7.x)
dashboard/
  runner.py          # GameRunner: Engine + Live-Snapshot + Event-Log
  auth.py            # Admin-Login, Passwort-Hashing
  routes.py          # Live/SSE, Datenseiten, God-Mode
  __init__.py        # App-Factory (Login/CSRF/Limiter)
templates/           # base, login, live (SSE), table, test (God-Mode)
alembic/             # Migrationen
tests/               # pytest
```

Spaetere Phasen ergaenzen `render/`.
