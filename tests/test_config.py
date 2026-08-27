"""Tests fuer die Konfiguration."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.config import Config


def test_defaults_without_env(monkeypatch):
    # Alle relevanten Env-Variablen entfernen -> Defaults greifen.
    for key in ("APP_ENV", "LOG_LEVEL", "LOG_DIR", "LOG_TO_FILE", "DATABASE_URL",
                "REDIS_URL", "DASHBOARD_PORT", "DASHBOARD_SECRET_KEY",
                "TIKTOK_UNIQUE_ID", "EULER_API_KEY"):
        monkeypatch.delenv(key, raising=False)

    config = Config.load(env_file=None)

    assert config.app_env == "development"
    assert config.log_level == "INFO"
    assert config.dashboard_port == 8060
    assert config.database_url.startswith("sqlite")
    assert config.is_production is False


def test_env_overrides(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("LOG_LEVEL", "debug")           # wird ge-uppercased
    monkeypatch.setenv("DASHBOARD_PORT", "9000")
    monkeypatch.setenv("DASHBOARD_SECRET_KEY", "s3cret")
    monkeypatch.setenv("LOG_TO_FILE", "false")

    config = Config.load(env_file=None)

    assert config.is_production is True
    assert config.log_level == "DEBUG"
    assert config.dashboard_port == 9000
    assert config.log_to_file is False


def test_invalid_port_raises(monkeypatch):
    monkeypatch.setenv("DASHBOARD_PORT", "70000")
    with pytest.raises(ValueError):
        Config.load(env_file=None)


def test_non_integer_port_raises(monkeypatch):
    monkeypatch.setenv("DASHBOARD_PORT", "abc")
    with pytest.raises(ValueError):
        Config.load(env_file=None)


def test_production_requires_secret(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("DASHBOARD_SECRET_KEY", raising=False)
    with pytest.raises(ValueError):
        Config.load(env_file=None)


def test_log_dir_is_path(monkeypatch):
    monkeypatch.setenv("LOG_DIR", "/tmp/cvb-logs")
    config = Config.load(env_file=None)
    assert isinstance(config.log_dir, Path)
    assert str(config.log_dir) == "/tmp/cvb-logs"
