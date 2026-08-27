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
alembic/             # Migrationen
tests/               # pytest
```

Spaetere Phasen ergaenzen `game/`, `tiktok/`, `render/`, `dashboard/`.
