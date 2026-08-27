"""Test: die Alembic-Migration baut das vollstaendige Schema (temp SQLite-Datei)."""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config as AlembicConfig
from sqlalchemy import create_engine, inspect

PROJECT_ROOT = Path(__file__).resolve().parent.parent

EXPECTED_TABLES = {
    "achievements", "boss_abilities", "boss_instances", "bosses", "classes",
    "gift_events", "gifts", "player_achievements", "player_events",
    "player_progression", "player_skills", "player_stats", "players",
    "round_events", "rounds", "settings", "skills", "status_effects",
}


def test_migration_creates_all_tables(tmp_path):
    db_file = tmp_path / "migrate_test.db"
    url = f"sqlite:///{db_file}"

    cfg = AlembicConfig(str(PROJECT_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
    cfg.cmd_opts = type("O", (), {"x": [f"db_url={url}"]})()  # -x db_url=...

    command.upgrade(cfg, "head")

    insp = inspect(create_engine(url))
    tables = set(insp.get_table_names())
    missing = EXPECTED_TABLES - tables
    assert not missing, f"Fehlende Tabellen: {missing}"
    assert "alembic_version" in tables
